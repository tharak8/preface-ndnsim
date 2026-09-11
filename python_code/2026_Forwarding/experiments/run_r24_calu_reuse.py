"""R24 -- why CALU pays in one suite and not the other.

R22 (forwarding suite) found alpha=1 inert at B=5 and harmful at B=50.
R23 (caching suite) found it worth +0.004..+0.015 SAT at 3-7.5 sigma. The two
suites differ in several ways; this isolates the one that matters.

The hypothesis is the reuse horizon. The forwarding suite leaves R_D=None, so a
cached copy expires with its content at T_D=40: retaining an item bought at
cost 1/n_i earns at most one lifetime of reuse, and the exponent mostly prices
futility. The caching suite sets R_D=200 against T_D=20, so a copy stays
servable for ten content lifetimes and the acquisition cost is amortised over
many hits -- which is exactly when paying to keep an expensive item is right.

If that is the mechanism, the CALU-LU margin should be a monotone function of
R_D/T_D and should vanish at R_D/T_D = 1. Everything else is held at the
caching suite's values, so the ratio is the only thing that moves.
"""
from __future__ import annotations

import numpy as np

from preface.config import caching_suite
from preface.engine import ORACLE, run_simulation
from preface.world import make_world

from .common import write_csv
from .common_rev import agg, run_many

N_SEEDS = 20
C_H = 6
RATIOS = [1, 2, 3, 4, 5, 8, 10, 15, 20]
RULES = ["lu", "calu"]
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
    cfg0 = caching_suite().with_(C_H=C_H)
    world = make_world(cfg0, np.random.default_rng(0))
    target = float(np.mean([
        run_simulation(cfg0.with_(LAM=FIXED_LAM, RETENTION="lu"), world, ORACLE, seed=s)["mean_energy"]
        for s in range(5)]))
    print(f"caching suite, K={C_H}, T_D={cfg0.T_D}, matched at {target:.3f} probes/slot\n", flush=True)

    headers = ["X_reuse_ratio", "X_R_D"]
    for r in RULES:
        for m in METRICS:
            headers += [f"Y_{r}_{m}", f"Y_{r}_{m}_error", f"Y_{r}_{m}_ci95"]
    headers += [f"Y_delta_{m}" for m in METRICS] + [f"Y_sigma_{m}" for m in METRICS]

    rows = []
    for ratio in RATIOS:
        R_D = ratio * cfg0.T_D
        row, stats = [ratio, R_D], {}
        for rule in RULES:
            cfg = cfg0.with_(R_D=R_D, RETENTION=rule)
            lam = calibrate(cfg, world, target)
            runs = run_many([(cfg.with_(LAM=lam), world, ORACLE, s) for s in range(N_SEEDS)])
            stats[rule] = {m: agg([r[m] for r in runs]) for m in METRICS}
            for m in METRICS:
                row += [f"{x:.17g}" for x in stats[rule][m]]
        deltas, sigmas = [], []
        for m in METRICS:
            d = stats["calu"][m][0] - stats["lu"][m][0]
            s = float(np.hypot(stats["calu"][m][1], stats["lu"][m][1])) or 1e-12
            deltas.append(d); sigmas.append(d / s)
        row += [f"{d:.17g}" for d in deltas] + [f"{s:.17g}" for s in sigmas]
        rows.append(row)
        print(f"R_D/T_D={ratio:<3} (R_D={R_D:<4}) lu={stats['lu']['SAT'][0]:.4f} "
              f"calu={stats['calu']['SAT'][0]:.4f}   "
              + "  ".join(f"d{m}={d:+.4f}({s:+.1f}s)" for m, d, s in zip(METRICS, deltas, sigmas)),
              flush=True)
    write_csv("forwarding/2026_1caching_calu_reuse.csv", headers, rows)


if __name__ == "__main__":
    main()
