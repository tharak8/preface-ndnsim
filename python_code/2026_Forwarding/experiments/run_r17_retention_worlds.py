"""R17 (review item 14) -- the retention comparison over producer populations.

Retention is a named contribution and its margins (LU over LRU: 116% at K=1,
16% at K=10) were single-population. Same denominator as the rest: 20
populations, lambda recalibrated per (rule, world, capacity) to a common
realised energy.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import ORACLE

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many, world_factory

N_WORLDS = 20
N_SEEDS = 2
TARGET_ENERGY = 2.0
CAPACITIES = [1, 5, 10]
RULES = ["lru", "lu", "lfu"]


def main():
    base = forwarding_suite()
    per_world = {}
    for w in range(N_WORLDS):
        for K in CAPACITIES:
            world = world_factory(base.with_(C_H=K), w)
            for rule in RULES:
                cfg = base.with_(C_H=K, RETENTION=rule)
                lam = calibrate_parallel(cfg, world, ORACLE, TARGET_ENERGY)
                runs = run_many([(cfg.with_(LAM=lam), world, ORACLE, s) for s in range(N_SEEDS)])
                per_world.setdefault((K, rule), []).append(
                    float(np.mean([r["HR"] for r in runs])))
        print(f"world {w} done", flush=True)

    headers = ["X_cache_capacity"]
    for rule in RULES:
        headers += [f"Y_{rule}", f"Y_{rule}_error", f"Y_{rule}_ci95"]
    headers += ["Y_lu_over_lru_pct", "Y_sigma_worlds", "Y_frac_worlds_lu_ahead"]
    rows = []
    for K in CAPACITIES:
        row = [K]
        for rule in RULES:
            row += list(agg(per_world[(K, rule)]))
        lu = np.array(per_world[(K, "lu")]); lru = np.array(per_world[(K, "lru")])
        d = lu - lru
        m_d, se_d, _ = agg(d)
        sig = m_d / se_d if se_d > 0 else float("inf")
        row += [100 * (lu.mean() / lru.mean() - 1), sig, float((d > 0).mean())]
        rows.append(row)
        print(f"K={K:<3} LU={lu.mean():.4f} LRU={lru.mean():.4f} "
              f"({100*(lu.mean()/lru.mean()-1):+.1f}%, {sig:+.1f} sigma, "
              f"LU ahead in {100*(d>0).mean():.0f}%)", flush=True)
    write_csv("forwarding/2026_1forwarding_retention_worlds.csv", headers, rows)


if __name__ == "__main__":
    main()
