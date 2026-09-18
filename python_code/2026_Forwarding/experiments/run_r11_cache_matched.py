"""R11 (review item 23) -- the cache-capacity sweep at matched realised energy,
over the full capacity axis, so it can replace the fixed-lambda sweep in the
body of the paper rather than being an appended correction to it.

R7 established that the K=1 hit-rate reversal is an artefact of holding lambda
at its K=10 calibration. This runs the whole axis properly: lambda recalibrated
per (policy, retention rule, capacity) to a common realised energy, PreFACE
against FRESH and LA, all three metrics.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, LA, ORACLE
from preface.world import make_world

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many

N_SEEDS = 10
TARGET_ENERGY = 2.0
CAPACITIES = [1, 2, 5, 10, 15, 20, 30, 50]
RULES = ["lru", "lu"]
METRICS = [("SAT", "SAT"), ("HR", "HR"), ("J_norm", "RToF")]


def main():
    cfg0 = forwarding_suite()
    world = make_world(cfg0, np.random.default_rng(0))

    for rule in RULES:
        data = {m: {p: [] for p in ("proposed", "fresh", "la")} for _, m in METRICS}
        for K in CAPACITIES:
            cfg = cfg0.with_(C_H=K, RETENTION=rule)
            out = {}
            for name, pol in (("proposed", ORACLE), ("fresh", FRESH), ("la", LA)):
                lam = cfg.LAM if pol is LA else calibrate_parallel(cfg, world, pol, TARGET_ENERGY)
                runs = run_many([(cfg.with_(LAM=lam), world, pol, s) for s in range(N_SEEDS)])
                out[name] = {key: agg([r[key] for r in runs]) for key, _ in METRICS}
            for key, mname in METRICS:
                for name in ("proposed", "fresh", "la"):
                    data[mname][name].append(out[name][key])
            print(f"[{rule}] K={K:<3} SAT: PA={out['proposed']['SAT'][0]:.4f} "
                  f"FR={out['fresh']['SAT'][0]:.4f}  HR: PA={out['proposed']['HR'][0]:.4f} "
                  f"FR={out['fresh']['HR'][0]:.4f}", flush=True)

        for _, mname in METRICS:
            headers = ["X_cache_capacity"]
            for name in ("proposed", "fresh", "la"):
                headers += [f"Y_{name}", f"Y_{name}_error", f"Y_{name}_ci95"]
            rows = []
            for i, K in enumerate(CAPACITIES):
                row = [K]
                for name in ("proposed", "fresh", "la"):
                    row += list(data[mname][name][i])
                rows.append(row)
            suffix = "" if rule == "lru" else f"_{rule}"
            write_csv(f"forwarding/2026_1forwarding_{mname}_cache_matched{suffix}.csv", headers, rows)


if __name__ == "__main__":
    main()
