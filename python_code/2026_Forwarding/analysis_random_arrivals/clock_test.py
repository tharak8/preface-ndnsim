"""Small test of the publication clock (cfg.FRESHNESS_CLOCK) at the nominal point.

For each clock, lambda is bisected to E* = 0.4 for PreFACE and for FRESH, then each arm runs over
several traffic seeds. Reported: the metrics, PreFACE's lead over FRESH, and, for the
publication clock, the random-arrival model's prediction at the same lambda.
"""
import sys
import numpy as np
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding")
import preface.engine as E
from preface.config import forwarding_suite
from preface.analytical import analytical_prediction_random
from experiments.common import sliced_world

TARGET, SEEDS = 0.4, range(5)
for clock in ("episode", "publication"):
    cfg = forwarding_suite(B=1.0, FRESHNESS_CLOCK=clock)
    w = sliced_world(cfg)
    res = {}
    for arm, pol in (("proposed", E.ORACLE), ("fresh", E.FRESH)):
        lam = E.calibrate_lambda(cfg, w, pol, TARGET, seed=0, hi=100.0, iters=16)
        rs = [E.run_simulation(cfg.with_(LAM=lam), w, pol, s) for s in SEEDS]
        m = {k: float(np.mean([r[k] for r in rs])) for k in ("SAT", "J_norm", "HR", "mean_energy")}
        se = {k: float(np.std([r[k] for r in rs], ddof=1) / np.sqrt(len(rs))) for k in ("SAT", "J_norm", "HR")}
        res[arm] = m
        line = (f"{clock:11s} {arm:8s} lam={lam:8.4f}  SAT={m['SAT']:.4f}±{se['SAT']:.4f}"
                f"  J={m['J_norm']:.3f}±{se['J_norm']:.3f}  HR={m['HR']:.4f}±{se['HR']:.4f}"
                f"  E={m['mean_energy']:.4f}")
        if clock == "publication":
            p = analytical_prediction_random(cfg, w, arm == "proposed", lam)
            line += f"  | model SAT={p[0]:.4f} J={p[1]:.3f} HR={p[2]:.4f}"
        print(line, flush=True)
    lead = {k: 100 * (res["proposed"][k] / res["fresh"][k] - 1) for k in ("SAT", "J_norm", "HR")}
    print(f"{clock:11s} PreFACE lead over FRESH: SAT {lead['SAT']:+.0f}%  J {lead['J_norm']:+.0f}%  HR {lead['HR']:+.0f}%",
          flush=True)
