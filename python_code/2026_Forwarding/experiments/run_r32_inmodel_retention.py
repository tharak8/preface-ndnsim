"""R32 -- the retention comparison run inside the paper's own assumptions.

Assumption 6 gives every item the lifetime T_D and zero value once expired;
Assumption 4 has all cached copies go stale at a period boundary. The caching
suite violates both: R_D=200 against T_D=20 keeps a copy servable for ten
content lifetimes. Every retention number in Section X-J was therefore obtained
outside the model the propositions are stated under.

This re-runs it in-model -- R_D=None, so residual_cap == T_D and a copy expires
with its content -- keeping everything else fixed. LUF is included: measured
popularity times residual freshness, the CFPC family's two quantities estimated
from traffic rather than given, which is the nearest we can come to an external
caching baseline without that paper's admission pseudocode.
"""
from __future__ import annotations

import numpy as np

from preface.config import caching_suite
from preface.engine import ORACLE, run_simulation
from preface.world import make_world

from .common import write_csv
from .common_rev import agg, run_many

N_SEEDS = 20
CAPACITIES = [1, 2, 3, 4, 5, 6, 8, 10]
RULES = ["lru", "lfu", "luf", "lu", "calu"]
METRICS = ["SAT", "HR", "J_norm"]
FIXED_LAM = 0.005


def calibrate(cfg, world, target, lo=0.0, hi=2.0, iters=28, seed=0):
    for _ in range(iters):
        mid = (lo + hi) / 2
        if run_simulation(cfg.with_(LAM=mid), world, ORACLE, seed=seed)["mean_energy"] > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def main():
    # in-model: a cached copy expires with its content.
    cfg0 = caching_suite().with_(R_D=None)
    world = make_world(cfg0, np.random.default_rng(0))
    print(f"in-model caching suite: T_D={cfg0.T_D}, residual cap={cfg0.residual_cap} "
          f"(R_D={cfg0.R_D})\n", flush=True)

    headers = ["X_cache_capacity"]
    for r in RULES:
        for m in METRICS:
            headers += [f"Y_{r}_{m}", f"Y_{r}_{m}_error", f"Y_{r}_{m}_ci95"]
    rows = []
    for K in CAPACITIES:
        target = float(np.mean([
            run_simulation(cfg0.with_(C_H=K, RETENTION="lu", LAM=FIXED_LAM), world, ORACLE, seed=s)["mean_energy"]
            for s in range(3)]))
        row, st = [K], {}
        for rule in RULES:
            cfg = cfg0.with_(C_H=K, RETENTION=rule)
            lam = calibrate(cfg, world, target)
            runs = run_many([(cfg.with_(LAM=lam), world, ORACLE, s) for s in range(N_SEEDS)])
            st[rule] = {m: agg([r[m] for r in runs]) for m in METRICS}
            for m in METRICS:
                row += [f"{x:.17g}" for x in st[rule][m]]
        rows.append(row)
        d = st["calu"]["SAT"][0] - st["lu"]["SAT"][0]
        sd = float(np.hypot(st["calu"]["SAT"][1], st["lu"]["SAT"][1])) or 1e-12
        u = st["lu"]["SAT"][0] / st["lru"]["SAT"][0] - 1
        print(f"K={K:<3} " + "  ".join(f"{r}={st[r]['SAT'][0]:.4f}" for r in RULES)
              + f"   CALU-LU={d:+.4f}({d/sd:+.1f}s)  LU/LRU={100*u:+.1f}%", flush=True)
    write_csv("forwarding/2026_1caching_inmodel.csv", headers, rows)


if __name__ == "__main__":
    main()
