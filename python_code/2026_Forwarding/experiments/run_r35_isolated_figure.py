"""R35 -- the isolating experiment (s=0) on both axes, for a figure matching Fig. 7.

Fig. 7 shows the five retention rules against cache capacity and against channel state at
s=0.8. This produces the same two panels at s=0, where rho cancels from every utility and
link quality is the only thing separating items, so the two figures can be read side by
side and the reader can see what removing the popularity signal does to each rule.

Same protocol as R30/R31/R34: lambda recalibrated per rule per point against a target set
by LU at a fixed price, 20 seeds, world rebuilt per channel setting. CFPC is included so
the series match Fig. 7 exactly -- and it is the interesting one here, since with demand
uniform its EWMA popularity estimate has nothing to learn.
"""
from __future__ import annotations

import numpy as np

from preface.config import caching_suite
from preface.engine import ORACLE, run_simulation
from preface.world import make_world

from .common import write_csv
from .common_rev import agg, run_many

N_SEEDS = 20
CAPACITIES = [2, 3, 4, 5, 6, 8, 10]
HIGHS = [0.05, 0.1, 0.2, 0.35, 0.5, 0.65, 0.8]
RULES = ["lru", "lfu", "cfpc", "lu", "calu"]     # same series, same order, as Fig. 7
METRICS = ["SAT", "HR", "J_norm"]
FIXED_LAM = 0.005
BASE_C_H = 6


def calibrate(cfg, world, target, lo=0.0, hi=2.0, iters=30, seed=0):
    for _ in range(iters):
        mid = (lo + hi) / 2
        if run_simulation(cfg.with_(LAM=mid), world, ORACLE, seed=seed)["mean_energy"] > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def measure(cfg0, world, xlabel, xval):
    target = float(np.mean([
        run_simulation(cfg0.with_(RETENTION="lu", LAM=FIXED_LAM), world, ORACLE, seed=s)["mean_energy"]
        for s in range(3)]))
    row, st = [xval], {}
    for rule in RULES:
        cfg = cfg0.with_(RETENTION=rule)
        lam = calibrate(cfg, world, target)
        runs = run_many([(cfg.with_(LAM=lam), world, ORACLE, s) for s in range(N_SEEDS)])
        st[rule] = {m: agg([r[m] for r in runs]) for m in METRICS}
        for m in METRICS:
            row += [f"{x:.17g}" for x in st[rule][m]]
    d = st["calu"]["SAT"][0] - st["lu"]["SAT"][0]
    sg = float(np.hypot(st["calu"]["SAT"][1], st["lu"]["SAT"][1])) or 1e-12
    print(f"{xlabel}={xval:<6} target={target:5.2f}  "
          + "  ".join(f"{r}={st[r]['SAT'][0]:.4f}" for r in RULES)
          + f"   CALU-LU={d:+.4f}({d/sg:+.1f}s)", flush=True)
    return row


def headers_for(xname):
    h = [xname]
    for r in RULES:
        for m in METRICS:
            h += [f"Y_{r}_{m}", f"Y_{r}_{m}_error", f"Y_{r}_{m}_ci95"]
    return h


def main():
    print("=== capacity axis, s=0 ===", flush=True)
    cfg_cap = caching_suite().with_(S=0.0)
    world_cap = make_world(cfg_cap, np.random.default_rng(0))
    assert np.allclose(world_cap.RHO, world_cap.RHO[0])
    rows = [measure(cfg_cap.with_(C_H=K), world_cap, "K", K) for K in CAPACITIES]
    write_csv("forwarding/2026_1caching_isolatedfig_cap.csv", headers_for("X_cache_capacity"), rows)

    print("\n=== channel axis, s=0, K=6 ===", flush=True)
    rows = []
    for high in HIGHS:
        cfg0 = caching_suite().with_(S=0.0, C_H=BASE_C_H, N_LINK_HIGH=high)
        w = make_world(cfg0, np.random.default_rng(0))
        rows.append(measure(cfg0, w, "n_max", high))
    write_csv("forwarding/2026_1caching_isolatedfig_link.csv", headers_for("X_link_high"), rows)


if __name__ == "__main__":
    main()
