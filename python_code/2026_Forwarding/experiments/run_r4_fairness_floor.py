"""R4 (review item 17) -- the floored-demand variant, as a tunable knob.

The admission test uses max(rho_c, f * mean(rho)) in place of rho_c. f=0 is the
unmodified rule; as f grows the weight flattens and the rule approaches FRESH.
Every setting is calibrated to the same realised energy, so the resulting curve
is a Pareto front of aggregate service against per-item fairness at fixed cost,
not a comparison of policies that spend differently.

Implementation note: the floor is applied to the *policy's* rho vector only
(World.RHO), never to demand generation, which is driven by World.p_pop -- so
the traffic is identical across settings and only the decision rule changes.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, ORACLE, run_simulation
from preface.world import World, make_world

from .common import write_csv
from .common_rev import agg, calibrate_parallel, head_tail_jain, run_many

N_SEEDS = 10
TARGET_ENERGY = 2.0
FLOORS = [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 4.0]


def floored_world(world: World, f: float) -> World:
    rho = np.maximum(world.RHO, f * world.RHO.mean())
    return World(D_TRUE=world.D_TRUE, N_LINK=world.N_LINK, p_pop=world.p_pop,
                 RHO=rho, OFFSET=world.OFFSET, PERIOD_ON=world.PERIOD_ON)


def main():
    cfg = forwarding_suite()
    world = make_world(cfg, np.random.default_rng(0))

    headers = ["X_rho_floor", "Y_lambda",
               "Y_SAT", "Y_SAT_error", "Y_SAT_ci95",
               "Y_HR", "Y_HR_error", "Y_HR_ci95",
               "Y_J", "Y_J_error", "Y_J_ci95",
               "Y_head_SAT", "Y_head_SAT_error", "Y_head_SAT_ci95",
               "Y_tail_SAT", "Y_tail_SAT_error", "Y_tail_SAT_ci95",
               "Y_Jain", "Y_Jain_error", "Y_Jain_ci95"]
    rows = []

    variants = [(f"{f:g}", floored_world(world, f), ORACLE) for f in FLOORS]
    variants.append(("fresh", world, FRESH))   # the f -> infinity limit, for reference

    for label, w_policy, policy in variants:
        lam = calibrate_parallel(cfg, w_policy, policy, TARGET_ENERGY)
        runs = run_many([(cfg.with_(LAM=lam), w_policy, policy, s) for s in range(N_SEEDS)])
        ht = [head_tail_jain(cfg, world, r) for r in runs]
        row = [label, lam]
        row += list(agg([r["SAT"] for r in runs]))
        row += list(agg([r["HR"] for r in runs]))
        row += list(agg([r["J_norm"] for r in runs]))
        row += list(agg([h[0] for h in ht]))
        row += list(agg([h[1] for h in ht]))
        row += list(agg([h[2] for h in ht]))
        rows.append(row)
        print(f"floor={label:<6} lam={lam:7.4f} SAT={row[2]:.4f} HR={row[5]:.4f} "
              f"head={row[11]:.4f} tail={row[14]:.4f} Jain={row[17]:.4f}", flush=True)

    write_csv("forwarding/2026_1forwarding_fairness_floor.csv", headers, rows)


if __name__ == "__main__":
    main()
