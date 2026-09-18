"""R7 -- does the single-slot hit-rate reversal survive the retention rule?

Section IX-G reports PreFACE behind FRESH on HR at K=1, and the paper now leads
on that finding. Every forwarding sweep runs LRU retention (see
run_r5_retention.py), and R5 shows LRU is much the worst rule at K=1, so the
reversal has to be re-tested under Eq. 11 before it can be claimed as a
property of the forwarding rule rather than of the cache it was measured over.

Small cache capacities only, both policies, both retention rules, lambda
calibrated per (policy, rule, capacity) to a common realised energy.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, ORACLE
from preface.world import make_world

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many

N_SEEDS = 10
TARGET_ENERGY = 2.0
CAPACITIES = [1, 2, 5, 10]
RULES = ["lru", "lu"]


def main():
    cfg = forwarding_suite()
    world = make_world(cfg, np.random.default_rng(0))

    headers = ["X_cache_capacity", "X_retention",
               "Y_proposed_HR", "Y_proposed_HR_error", "Y_proposed_HR_ci95",
               "Y_fresh_HR", "Y_fresh_HR_error", "Y_fresh_HR_ci95",
               "Y_proposed_SAT", "Y_proposed_SAT_error", "Y_proposed_SAT_ci95",
               "Y_fresh_SAT", "Y_fresh_SAT_error", "Y_fresh_SAT_ci95"]
    rows = []
    for K in CAPACITIES:
        for rule in RULES:
            cfg_k = cfg.with_(C_H=K, RETENTION=rule)
            out = {}
            for name, pol in (("proposed", ORACLE), ("fresh", FRESH)):
                lam = calibrate_parallel(cfg_k, world, pol, TARGET_ENERGY)
                runs = run_many([(cfg_k.with_(LAM=lam), world, pol, s) for s in range(N_SEEDS)])
                out[name] = (agg([r["HR"] for r in runs]), agg([r["SAT"] for r in runs]))
            rows.append([K, rule, *out["proposed"][0], *out["fresh"][0],
                         *out["proposed"][1], *out["fresh"][1]])
            hr_p, hr_f = out["proposed"][0], out["fresh"][0]
            ce = float(np.hypot(hr_p[1], hr_f[1]))
            print(f"K={K:<3} {rule:<5} HR: PA={hr_p[0]:.4f} FR={hr_f[0]:.4f} "
                  f"diff={hr_p[0]-hr_f[0]:+.4f} ({(hr_p[0]-hr_f[0])/ce:+.1f} sigma)  "
                  f"SAT: PA={out['proposed'][1][0]:.4f} FR={out['fresh'][1][0]:.4f}", flush=True)
    write_csv("forwarding/2026_1forwarding_cache_ordering.csv", headers, rows)


if __name__ == "__main__":
    main()
