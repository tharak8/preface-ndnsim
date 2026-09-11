"""R36 -- the failure premium as a continuous axis, over every sweep axis.

Supersedes R21, which sampled five populations at four premium values on two
axes and reported no between-population error. That was enough to show the
direction of the effect and not enough to place a boundary, and the boundaries
are the point: Section XI states the operating region as three crossings
(aggregate load, catalogue size, budget), and each of them is a function of how
much a failed probe costs.

Two things changed in the model underneath this sweep, both in
forward_step_core and its analytical twin:

  * the admission rule now prices a probe at its *expected* energy
    e_bar_i = d_i n_i e^R + (1 - d_i n_i) e^N (Remark 2 promoted into (6)),
    so a long-shot probe is charged nearly the full failure cost rather than
    the success cost. The rule is therefore premium-aware, not merely
    premium-charged;
  * every baseline path (vanilla, NFD, LA) charges the premium too. Before,
    only the proposed policy did, which silently handed the baselines a
    discount at exactly the settings this sweep is about.

Protocol follows the sweeps: lambda is calibrated per (world, premium) at the
nominal point to a common realised energy, then held while the axis varies, so
every comparison stays matched-energy as the cost model changes.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, ORACLE

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many, world_factory

N_WORLDS = 20
N_SEEDS = 3
TARGET_ENERGY = 2.0

# e^N / e^R. 1.0 is the outcome-independent (6); the CC2538 row of the radio
# table puts idle listen at 0.99 of transmit, so a probe that times out after a
# full wake-window sits well above 1.
RATIOS = [1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0]

# The five axes Section XI reports crossings on. Nominal is C=200, GAMMA=0.05
# (C*gamma=10), N=50, K=10, B=5, s=0.8.
AXES = {
    "load_Cgamma": [(200 * g, dict(GAMMA=g)) for g in (0.02, 0.03, 0.04, 0.05, 0.06, 0.08)],
    "producers":   [(n, dict(N=n)) for n in (50, 60, 70, 80, 90, 100)],
    "cache_K":     [(k, dict(C_H=k)) for k in (1, 2, 5, 10, 20)],
    "budget_B":    [(b, dict(B=float(b))) for b in (1, 2, 3, 5, 10)],
    "skew_s":      [(s, dict(S=s)) for s in (0.4, 0.6, 0.8, 1.0, 1.2)],
}
METRICS = ("SAT", "HR", "J_norm")


def _crossing(xs, gaps):
    """Axis value where the mean gap changes sign, by linear interpolation.
    None if the gap never crosses zero over the sampled range."""
    for i in range(len(xs) - 1):
        g0, g1 = gaps[i], gaps[i + 1]
        if g0 == 0:
            return float(xs[i])
        if (g0 < 0) != (g1 < 0):
            return float(xs[i] + (xs[i + 1] - xs[i]) * (-g0) / (g1 - g0))
    return None


def main():
    base = forwarding_suite()
    # acc[(ratio, axis, x, metric)] -> list over worlds of (proposed, fresh)
    acc: dict = {}

    for w in range(N_WORLDS):
        for r in RATIOS:
            cfg_r = base.with_(E_FAIL_RATIO=r)
            world_nom = world_factory(cfg_r, w)
            lam_p = calibrate_parallel(cfg_r, world_nom, ORACLE, TARGET_ENERGY)
            lam_f = calibrate_parallel(cfg_r, world_nom, FRESH, TARGET_ENERGY)

            tasks, index = [], []
            for axis, points in AXES.items():
                for x, over in points:
                    cfg = cfg_r.with_(**over)
                    # Always rebuild, as R21 does. world_factory derives RHO
                    # from C*GAMMA and p_pop from S, so reusing the nominal
                    # world silently freezes the load and skew axes at their
                    # nominal values -- the sweep then varies a config field
                    # that never reaches the simulation. Rebuilding is cheap
                    # next to a 20k-slot run and is deterministic in (cfg, w).
                    wl = world_factory(cfg, w)
                    for pol, lam in ((ORACLE, lam_p), (FRESH, lam_f)):
                        for s in range(N_SEEDS):
                            tasks.append((cfg.with_(LAM=lam), wl, pol, s))
                            index.append((axis, x, pol.name))
            res = run_many(tasks)

            grouped: dict = {}
            for k, out in zip(index, res):
                grouped.setdefault(k, []).append(out)
            for axis, points in AXES.items():
                for x, _ in points:
                    for met in METRICS:
                        p = float(np.mean([o[met] for o in grouped[(axis, x, "oracle")]]))
                        f = float(np.mean([o[met] for o in grouped[(axis, x, "fresh")]]))
                        acc.setdefault((r, axis, x, met), []).append((p, f))
        print(f"world {w} done", flush=True)

    rows, cross_rows = [], []
    for r in RATIOS:
        for axis, points in AXES.items():
            sat_gaps = []
            for x, _ in points:
                for met in METRICS:
                    a = np.array(acc[(r, axis, x, met)])
                    diff = a[:, 0] - a[:, 1]
                    ahead = float((diff > 0).mean())
                    rows.append([r, axis, x, met, *agg(a[:, 0]), *agg(a[:, 1]),
                                 *agg(diff), ahead])
                    if met == "SAT":
                        sat_gaps.append(float(diff.mean()))
            xs = [x for x, _ in points]
            cross_rows.append([r, axis, _crossing(xs, sat_gaps)])

    headers = ["X_efail_ratio", "X_axis", "X_value", "X_metric"]
    for n in ("proposed", "fresh", "diff"):
        headers += [f"Y_{n}", f"Y_{n}_error", f"Y_{n}_ci95"]
    headers += ["Y_frac_worlds_pa_ahead"]
    write_csv("forwarding/2026_1forwarding_energy_premium.csv", headers, rows)
    write_csv("forwarding/2026_1forwarding_energy_premium_crossings.csv",
              ["X_efail_ratio", "X_axis", "Y_sat_crossing"], cross_rows)

    print(f"\n{'premium':>8}  " + "  ".join(f"{a:>14}" for a in AXES))
    for r in RATIOS:
        cells = []
        for axis in AXES:
            c = next(cr[2] for cr in cross_rows if cr[0] == r and cr[1] == axis)
            cells.append("none" if c is None else f"{c:.2f}")
        print(f"{r:>8.2f}  " + "  ".join(f"{c:>14}" for c in cells))


if __name__ == "__main__":
    main()
