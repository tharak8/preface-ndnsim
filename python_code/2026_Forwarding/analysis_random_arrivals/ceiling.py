"""Distance of PreFACE from the relaxed optimum (Corollary: the ceiling), at the paper's world.

forwarding_suite(B=1) and the population ndnSIM runs at --worldSeed=1 (read from the header of a
two-slot --probeLogFile run, ndnsim_world1.log; it is not sliced_world, see ndnsim_world.py).
For each
target E*, lambda is bisected for the optimal policy and for the deployed rule; each is mixed
between the two bracketing prices to spend E* exactly, as the Corollary prescribes.
"""
import json, sys
import numpy as np
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding")
from preface.config import forwarding_suite
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding/analysis_random_arrivals")
from ndnsim_world import world_from_probe_log
from preface.arrivals_mdp import solve, evaluate
from preface.analytical import resident_set

cfg = forwarding_suite(B=1.0)
w = world_from_probe_log("/Users/tharak/ndnSIM/python_code/2026_Forwarding/analysis_random_arrivals/ndnsim_world1.log", cfg)
T = cfg.T_D
g = cfg.GAMMA * w.p_pop


def item(c, lam, rule, kept):
    sol = solve(w.D_TRUE[c], w.N_LINK[c], T, cfg.C, g[c], lam, kept, rule)
    return evaluate(w.D_TRUE[c], w.N_LINK[c], T, sol, kept)


def totals(lam, rule):
    """Every fetched copy kept until it expires, unless the period's fetches overflow the store
    (preface.analytical.resident_set)."""
    outs = [item(c, lam, rule, True) for c in range(cfg.N)]
    keep = resident_set(np.array([o["ps"] for o in outs]), w.RHO, cfg.C_H)
    for c in np.flatnonzero(~keep):
        outs[c] = item(c, lam, rule, False)
    tot = {k: sum(o[k] for o in outs) for k in ("served", "hits", "fresh", "probes", "issued")}
    I = tot["issued"]
    return dict(SAT=tot["served"] / I, HR=tot["hits"] / I, J=tot["fresh"] / I, E=tot["probes"] / T)


def at_energy(E, rule):
    lo, hi = 1e-2, 1e4
    for _ in range(22):
        mid = np.sqrt(lo * hi)
        if totals(mid, rule)["E"] > E:
            lo = mid
        else:
            hi = mid
    a, b = totals(lo, rule), totals(hi, rule)            # a spends more than E, b at most E
    x = 0.0 if a["E"] == b["E"] else (E - b["E"]) / (a["E"] - b["E"])
    return hi, {k: x * a[k] + (1 - x) * b[k] for k in a}


out = {}
for E in (0.1, 0.2, 0.4):
    for rule in ("opt", "preface"):
        lam, r = at_energy(E, rule)
        out[f"{E}:{rule}"] = dict(lam=lam, **r)
        print(f"E*={E} {rule:8s} lam={lam:9.3f} SAT={r['SAT']:.4f} HR={r['HR']:.4f} J={r['J']:.3f} E={r['E']:.4f}",
              flush=True)
    print(f"  PreFACE J vs ceiling: {100 * (out[f'{E}:preface']['J'] / out[f'{E}:opt']['J'] - 1):+.1f}%", flush=True)
open(sys.argv[1], "w").write