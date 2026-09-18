"""R15 (review item 20) -- a measured-popularity retention baseline.

RETENTION="luf" retains by (observed request count) x (residual freshness),
the two quantities the popularity-aware transient-content caching schemes
combine, with popularity measured by the router rather than given to it. It is
written from those schemes' published description and is not a port of any one
of them; the point of the comparison is whether *measuring* popularity, rather
than knowing it, changes the retention conclusion.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import ORACLE
from preface.world import make_world

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many

N_SEEDS = 10
TARGET_ENERGY = 2.0
CAPACITIES = [1, 2, 5, 10, 15, 20, 30, 50]
RULES = ["lru", "lu", "calu", "lfu", "luf"]


def main():
    cfg0 = forwarding_suite()
    world = make_world(cfg0, np.random.default_rng(0))
    headers = ["X"]
    for r in RULES:
        headers += [f"Y_{r}_HR", f"Y_{r}_HR_error", f"Y_{r}_HR_ci95",
                    f"Y_{r}_SAT", f"Y_{r}_SAT_error", f"Y_{r}_SAT_ci95", f"Y_{r}_lambda"]
    rows = []
    for K in CAPACITIES:
        row = [K]; line = [f"K={K}"]
        for rule in RULES:
            cfg = cfg0.with_(C_H=K, RETENTION=rule)
            lam = calibrate_parallel(cfg, world, ORACLE, TARGET_ENERGY)
            runs = run_many([(cfg.with_(LAM=lam), world, ORACLE, s) for s in range(N_SEEDS)])
            hr, sat = agg([r["HR"] for r in runs]), agg([r["SAT"] for r in runs])
            row += list(hr) + list(sat) + [lam]
            line.append(f"{rule}={hr[0]:.4f}")
        rows.append(row); print("  ".join(line), flush=True)
    write_csv("forwarding/2026_1forwarding_retention_cache5.csv", headers, rows)


if __name__ == "__main__":
    main()
