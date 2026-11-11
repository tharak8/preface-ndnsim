"""FRESH vs the model under the publication clock: which remaining difference is it?

Ladder at the matched-energy prices of clock_test.py: one-probe radio or relaxed, LRU or the
model's fixed top-C_H cache. Then, per item, served and hits per issued request for the model and
for the engine (LRU, one-probe radio), to see where the gap sits.
"""
import sys
import numpy as np
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding")
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding/analysis_random_arrivals")
import preface.engine as E
from preface.config import forwarding_suite
from preface.arrivals_mdp import QMAX, arrival_pmf, belief_seq, evaluate
from experiments.common import sliced_world
from debug_gap import patched, _route, _admit

LAM = {"proposed": 3.1868, "fresh": 15.7433}
SEEDS = range(5)


def engine(arm, radio, cache):
    cfg = forwarding_suite(B=1000.0 if radio else 1.0, LAM=LAM[arm])
    w = sliced_world(cfg)
    H = set(np.argsort(-w.RHO)[: cfg.C_H].tolist())
    patched(False, cache, H)
    pol = E.ORACLE if arm == "proposed" else E.FRESH
    rs = [E.run_simulation(cfg, w, pol, s) for s in SEEDS]
    E.route_arrivals, E._admit_to_cache = _route, _admit
    return rs


def model_items(arm):
    cfg = forwarding_suite(B=1.0); w = sliced_world(cfg); T = cfg.T_D
    H = set(np.argsort(-w.RHO)[: cfg.C_H].tolist())
    r = T - np.arange(T); hasq = np.arange(QMAX + 1) >= 1
    out = {}
    for c in range(cfg.N):
        wt = (w.RHO[c] if arm == "proposed" else 1.0) * r
        p = belief_seq(w.D_TRUE[c], w.N_LINK[c], T + 1) * w.N_LINK[c]
        a, pa = arrival_pmf(cfg.C, cfg.GAMMA * w.p_pop[c])
        sol = dict(a=a, pa=pa, P_search=(p[None, :] * wt[:, None] >= LAM[arm])[:, :, None] & hasq[None, None, :],
                   P_conf=(w.N_LINK[c] * wt >= LAM[arm])[:, None] & hasq[None, :])
        out[c] = evaluate(w.D_TRUE[c], w.N_LINK[c], T, sol, c in H)
    return w, H, out


if __name__ == "__main__":
    for arm in ("fresh", "proposed"):
        print(f"== {arm}", flush=True)
        for radio, cache in ((0, 0), (1, 0), (0, 1), (1, 1)):
            rs = engine(arm, radio, cache)
            g = lambda k: np.mean([x[k] for x in rs])
            print(f"  radio_relaxed={radio} fixed_cache={cache}: SAT={g('SAT'):.4f} J={g('J_norm'):.3f}"
                  f" HR={g('HR'):.4f} E={g('mean_energy'):.4f}", flush=True)
    for arm in ("fresh",):
        w, H, mo = model_items(arm)
        rs = engine(arm, 0, 0)
        sv = np.mean([x["served_by_c"] for x in rs], 0); iss = np.mean([x["issued_by_c"] for x in rs], 0)
        print(f"\n== {arm} per item: served/issued, model vs engine(LRU, one-probe)")
        for rank, c in enumerate(np.argsort(-w.RHO)):
            m = mo[c]["served"] / mo[c]["issued"]; e = sv[c] / iss[c]
            print(f"{rank+1:3d} H={int(c in H)} d={w.D_TRUE[c]:.2f} n={w.N_LINK[c]:.2f} rho={w.RHO[c]:.3f}"
                  f"  model={m:.3f} engine={e:.3f} diff={e - m:+.3f}")
