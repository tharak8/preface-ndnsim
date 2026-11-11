"""Per-item check: engine with all three model assumptions vs the exact model (arrivals_mdp)."""
import sys
import numpy as np
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding")
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding/analysis_random_arrivals")
sys.path.insert(0, "/Users/tharak/ndnSIM/results/paper")
import preface.engine as E
from preface.config import forwarding_suite
from preface.arrivals_mdp import QMAX, arrival_pmf, belief_seq, evaluate
from experiments.common import sliced_world
from harness import LAM_FIXED
from debug_gap import patched, _route, _admit

arm = sys.argv[1]; nseeds = int(sys.argv[2])
lam = LAM_FIXED[arm]
cfg = forwarding_suite(B=1000.0, LAM=lam); w = sliced_world(cfg); T = cfg.T_D
H = set(np.argsort(-w.RHO)[: cfg.C_H].tolist())
patched(True, True, H)
pol = E.ORACLE if arm == "proposed" else E.FRESH
rs = [E.run_simulation(cfg, w, pol, s) for s in range(nseeds)]
E.route_arrivals, E._admit_to_cache = _route, _admit
served = np.mean([r["served_by_c"] for r in rs], axis=0)
issued = np.mean([r["issued_by_c"] for r in rs], axis=0)
r_ = T - np.arange(T); hasq = np.arange(QMAX + 1) >= 1
tot_m = tot_e = 0
print("rank  H   d    n   rho  | served/issued model  engine")
for rank, c in enumerate(np.argsort(-w.RHO)):
    wt = (w.RHO[c] if arm == "proposed" else 1.0) * r_
    p = belief_seq(w.D_TRUE[c], w.N_LINK[c], T + 1) * w.N_LINK[c]
    a, pa = arrival_pmf(cfg.C, cfg.GAMMA * w.p_pop[c])
    sol = dict(a=a, pa=pa, P_search=(p[None, :] * wt[:, None] >= lam)[:, :, None] & hasq[None, None, :],
               P_conf=(w.N_LINK[c] * wt >= lam)[:, None] & hasq[None, :])
    o = evaluate(w.D_TRUE[c], w.N_LINK[c], T, sol, c in H)
    m, e = o["served"] / o["issued"], served[c] / issued[c]
    if rank < 15 or abs(m - e) > 0.03:
        print(f"{rank+1:4d} {int(c in H)} {w.D_TRUE[c]:.2f} {w.N_LINK[c]:.2f} {w.RHO[c]:.3f} | {m:.4f}  {e:.4f}  {e - m:+.4f}")
