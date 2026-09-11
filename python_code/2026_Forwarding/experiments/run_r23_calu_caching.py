"""R23 -- CALU in the caching suite, which is where it actually pays.

R22 swept the link-aware exponent in the *forwarding* suite under two budgets
and found it inert at B=5 and harmful at B=50. That was the wrong test bed for
the question. The forwarding suite sets R_D=None, so a cached copy expires with
its content at T_D=40; retaining an expensive item buys at most one lifetime of
reuse, and 1/n_i measures futility as much as cost.

The caching suite (preface/config.py::caching_suite) is the regime the retention
rule was written for:

    N=100, C=50, GAMMA=0.02, S=0.8, T_D=20, R_D=200, B=50, LAM=2.0,
    n_i in [0.01,0.8] (bimodal), d_i == 0.5, T_SLOTS=20000

Two differences carry the result. R_D=200 against T_D=20 means a cached copy
stays servable for ten content lifetimes, so retention compounds and the
re-acquisition cost is recovered many times over. And d_i is constant at 0.5,
so link quality is the *only* dispersion in fetch cost -- exactly the spread
alpha=1 is built to price, with no duty-cycle variation confounding it.

Swept K=1..10 under both protocols, since the two answer different questions:

  fixed   : every rule at one price, LAM=0.005
  matched : LAM recalibrated per rule per capacity (equal realised energy)

The suite's nominal LAM=2.0 is meaningless here and is not used: rho averages
0.010 in this suite (gamma=0.02 over C=50 consumers), so a price of 2.0 rejects
every probe and all four rules score exactly zero. The operating range is
LAM in [0, 0.02], which also rules out common_rev.calibrate_parallel -- it
bisects [0,50] in 12 steps, a resolution of 0.012, coarser than the whole
useful interval. This file bisects [0, 0.05] in 24 steps instead.

A rule that wins only at a fixed price can be winning by spending more, so the
matched run is the one that supports a claim.
"""
from __future__ import annotations

import numpy as np

from preface.config import caching_suite
from preface.engine import ORACLE, run_simulation
from preface.world import make_world

from .common import write_csv
from .common_rev import agg, run_many

N_SEEDS = 20
CAPACITIES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
RULES = ["lru", "lfu", "cfpc", "lu", "calu"]
METRICS = ["SAT", "HR", "J_norm"]
FIXED_LAM = 0.005


def calibrate(cfg, world, target, lo=0.0, hi=0.05, iters=24, seed=0):
    """Bisection on a bracket suited to this suite's price scale."""
    for _ in range(iters):
        mid = (lo + hi) / 2
        if run_simulation(cfg.with_(LAM=mid), world, ORACLE, seed=seed)["mean_energy"] > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def realised_energy(cfg, world, lam, seeds=5):
    runs = [run_simulation(cfg.with_(LAM=lam), world, ORACLE, seed=s)
            for s in range(seeds)]
    return float(np.mean([r["mean_energy"] for r in runs]))


def sweep(cfg0, world, target_energy, tag):
    """One capacity sweep. target_energy=None keeps the suite's own price."""
    headers = ["X_cache_capacity"]
    for r in RULES:
        for m in METRICS:
            headers += [f"Y_{r}_{m}", f"Y_{r}_{m}_error", f"Y_{r}_{m}_ci95"]
        headers.append(f"Y_{r}_lambda")
    rows, table = [], {}
    for K in CAPACITIES:
        row, table[K] = [K], {}
        for rule in RULES:
            cfg = cfg0.with_(C_H=K, RETENTION=rule)
            lam = (FIXED_LAM if target_energy is None
                   else calibrate(cfg, world, target_energy))
            runs = run_many([(cfg.with_(LAM=lam), world, ORACLE, s)
                             for s in range(N_SEEDS)])
            table[K][rule] = {}
            for m in METRICS:
                stat = agg([r[m] for r in runs])
                row += [f"{x:.17g}" for x in stat]
                table[K][rule][m] = stat
            row.append(f"{lam:.17g}")
        rows.append(row)

        lu, calu = table[K]["lu"], table[K]["calu"]
        parts = []
        for m in METRICS:
            d = calu[m][0] - lu[m][0]
            s = float(np.hypot(calu[m][1], lu[m][1])) or 1e-12
            parts.append(f"{m}={d:+.4f}({d/s:+.1f}s)")
        print(f"[{tag}] K={K:<3} " + "  ".join(
            f"{r}={table[K][r]['SAT'][0]:.4f}" for r in RULES)
            + "   CALU-LU " + " ".join(parts), flush=True)
    write_csv(f"forwarding/2026_1caching_retention_{tag}.csv", headers, rows)
    return table


def main():
    cfg = caching_suite()
    world = make_world(cfg, np.random.default_rng(0))
    print(f"caching suite: N={cfg.N} C={cfg.C} T_D={cfg.T_D} R_D={cfg.R_D} "
          f"B={cfg.B} n in [{cfg.N_LINK_LOW},{cfg.N_LINK_HIGH}] "
          f"d in [{cfg.D_LOW},{cfg.D_HIGH}]", flush=True)

    print("\n=== fixed price (LAM=%.4f) ===" % FIXED_LAM, flush=True)
    sweep(cfg, world, None, "fixed")

    target = realised_energy(cfg.with_(C_H=6, RETENTION="lu"), world, FIXED_LAM)
    print(f"\n=== matched energy (target {target:.3f} probes/slot) ===", flush=True)
    sweep(cfg, world, target, "matched")


if __name__ == "__main__":
    main()
