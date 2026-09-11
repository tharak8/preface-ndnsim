"""R19 (referee M6) -- the s=0 reduction, settled deterministically.

Remark 4 claims the demand-weighted threshold reduces *exactly* to the
freshness-only threshold at s=0 under a rescaled lambda. That is an exact
claim and was previously supported statistically, which is the wrong
instrument. At s=0 the demand weight is the constant rho = C*gamma/N, so
    rho*belief*n*(T_D-t) >= lambda_PA*e   <=>   belief*n*(T_D-t) >= lambda_FR*e
with lambda_FR = lambda_PA/rho, and the ranking is unchanged because a positive
constant cannot reorder. The two policies must therefore make identical
decisions in every slot. This checks that bit-for-bit.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, ORACLE, run_simulation
from preface.world import make_world

FIELDS = ("issued", "served", "hits", "energy_spent", "J", "SAT", "HR", "RToF",
          "episodes_started", "episodes_fetched", "episodes_gave_up")


def main(n_seeds=10, lam_pa=1.8494):
    cfg = forwarding_suite().with_(S=0.0)
    world = make_world(cfg, np.random.default_rng(0))
    rho = float(world.RHO[0])
    lam_fr = lam_pa / rho
    print(f"s=0: rho={rho:g} constant; lambda_PA={lam_pa}, lambda_FR=lambda_PA/rho={lam_fr:g}")

    all_ok = True
    for seed in range(n_seeds):
        a = run_simulation(cfg.with_(LAM=lam_pa), world, ORACLE, seed=seed)
        b = run_simulation(cfg.with_(LAM=lam_fr), world, FRESH, seed=seed)
        ok = all(a[f] == b[f] for f in FIELDS)
        ok &= bool(np.array_equal(a["served_by_c"], b["served_by_c"]))
        all_ok &= ok
        print(f"  seed {seed}: identical={ok}  SAT={a['SAT']:.17g}")
    print("EXACT REDUCTION HOLDS" if all_ok else "MISMATCH -- reduction is not exact")

    # and the contrast: independently bisected prices do NOT coincide, which is
    # what the earlier statistical comparison was measuring.
    from preface.engine import calibrate_lambda
    lp = calibrate_lambda(cfg, world, ORACLE, 2.0, seed=0)
    lf = calibrate_lambda(cfg, world, FRESH, 2.0, seed=0)
    ra = run_simulation(cfg.with_(LAM=lp), world, ORACLE, seed=0)
    rb = run_simulation(cfg.with_(LAM=lf), world, FRESH, seed=0)
    print(f"\nindependently bisected: lam_PA={lp:.4f} lam_FR={lf:.4f} "
          f"(ratio {lf/lp:.3f} vs exact {1/rho:g})")
    print(f"  SAT {ra['SAT']:.6f} vs {rb['SAT']:.6f}  -> gap {ra['SAT']-rb['SAT']:+.6f} "
          f"attributable to the bisection landing on different prices")


if __name__ == "__main__":
    main()
