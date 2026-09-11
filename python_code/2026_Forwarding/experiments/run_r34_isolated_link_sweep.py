"""R34 -- the isolating experiment against channel state.

R30 removes the popularity signal (s=0) so that link quality is the only thing
separating items, and measures the retention rules across cache capacity. That
leaves the other axis untested: the isolating argument says CALU's advantage is
avoided re-acquisition expense, which should therefore scale with how expensive
re-acquisition actually is. Sweeping the channel is the direct test, and R31
already does it at s=0.8.

This is R31 at s=0: N_LINK_HIGH swept with N_LINK_LOW fixed at 0.01 and C_H=6,
the world rebuilt at each setting because N_LINK is constructed there, and
lambda recalibrated per rule per point so that every comparison sits at matched
realised energy rather than at a common price a change in link quality would
silently revalue.

Prediction, if the mechanism is what R30 claims: the rules should be
indistinguishable where almost no probe succeeds (the resident set is never
contested) and CALU's margin over LU should widen as the spread of n_i grows,
because 1/n_i has more to discriminate with.
"""
from __future__ import annotations

import numpy as np

from preface.config import caching_suite
from preface.engine import ORACLE, run_simulation
from preface.world import make_world

from .common import write_csv
from .common_rev import agg, run_many

N_SEEDS = 20
HIGHS = [0.05, 0.1, 0.2, 0.35, 0.5, 0.65, 0.8]
RULES = ["lru", "lfu", "lu", "calu"]
METRICS = ["SAT", "HR", "J_norm"]
FIXED_LAM = 0.005
C_H = 6


def calibrate(cfg, world, target, lo=0.0, hi=0.4, iters=24, seed=0):
    for _ in range(iters):
        mid = (lo + hi) / 2
        if run_simulation(cfg.with_(LAM=mid), world, ORACLE, seed=seed)["mean_energy"] > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def main():
    headers = ["X_link_high"]
    for r in RULES:
        for m in METRICS:
            headers += [f"Y_{r}_{m}", f"Y_{r}_{m}_error", f"Y_{r}_{m}_ci95"]
    rows = []
    for high in HIGHS:
        cfg0 = caching_suite().with_(S=0.0, C_H=C_H, N_LINK_HIGH=high)
        world = make_world(cfg0, np.random.default_rng(0))
        assert np.allclose(world.RHO, world.RHO[0]), "s=0 must give a constant rho"
        target = float(np.mean([
            run_simulation(cfg0.with_(RETENTION="lu", LAM=FIXED_LAM), world, ORACLE, seed=s)["mean_energy"]
            for s in range(3)]))
        row, st = [high], {}
        for rule in RULES:
            cfg = cfg0.with_(RETENTION=rule)
            lam = calibrate(cfg, world, target)
            runs = run_many([(cfg.with_(LAM=lam), world, ORACLE, s) for s in range(N_SEEDS)])
            st[rule] = {m: agg([r[m] for r in runs]) for m in METRICS}
            for m in METRICS:
                row += [f"{x:.17g}" for x in st[rule][m]]
        rows.append(row)
        d = st["calu"]["SAT"][0] - st["lu"]["SAT"][0]
        sg = float(np.hypot(st["calu"]["SAT"][1], st["lu"]["SAT"][1])) or 1e-12
        print(f"n_high={high:<5} target={target:5.2f}  "
              + "  ".join(f"{r}={st[r]['SAT'][0]:.4f}" for r in RULES)
              + f"   CALU-LU={d:+.4f}({d/sg:+.1f}s)", flush=True)
    write_csv("forwarding/2026_1caching_isolated_link_sweep.csv", headers, rows)


if __name__ == "__main__":
    main()
