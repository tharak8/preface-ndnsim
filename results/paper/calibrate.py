"""Bisect lambda to a target realised energy -- a port of preface/engine.py::calibrate_lambda.

The reference calibrates on one seed at the full horizon. This bisects at a shorter horizon
(--calSlots, default 4000) because lambda* is a property of the threshold rather than of the
run length, and 12 iterations at 20000 slots would cost more than the sweep they serve. The
shortcut is checked, not assumed: verify.py recalibrates one point at the full horizon and
requires it to land within tolerance of the short-horizon lambda*.

Writes results/paper/lambda.json, keyed "<figure>:<X>:<arm>".
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor

from harness import OUT, flags_for, run_sim
from harness import CEILING_LAM  # noqa: E402
from spec import BUDGET_LEVELS, CACHE_X, ENERGY_X, FIGURES, NOMINAL_ENERGY, TARGET_ENERGY_CACHE

# The sweeps that used to hold harness.LAM_FIXED and are energy-matched since 2026-10-28.
MATCHED = ("producers", "producers_fixedratio", "skew", "gamma", "case1_skew", "case1_gamma", "case1_link", "case1_skew_e1")

LAMBDA_JSON = OUT / "lambda.json"
CAL_SEEDS = 3        # traffic seeds averaged at each bisection step


def calibrate_one(job):
    """engine.py's bisection verbatim: energy above target -> raise the price, else lower it."""
    key, target, cal_slots, seed, overrides = job
    arm = key.rsplit(":", 1)[1]
    # One seed at a short horizon left the arms up to 8% apart in realised energy over the
    # sweep's seeds (2026-11-14 review). The energy at each step is now the mean over
    # CAL_SEEDS traffic seeds, so the bisection targets what the sweep will actually spend.
    if target >= 1.0:
        return key, CEILING_LAM          # see harness.CEILING_LAM
    seeds = [seed + k for k in range(CAL_SEEDS)]
    lo, hi = 0.0, 200.0
    for _ in range(14):
        mid = (lo + hi) / 2
        es = []
        for sd in seeds:
            flags = flags_for(arm, mid, sd, **overrides)
            flags["nSlots"] = cal_slots
            r = run_sim(flags)
            e = r.get("mean_energy_per_slot", float("nan"))
            if e != e:
                raise RuntimeError(f"{key}: calibration run failed: {r.get('error')}")
            es.append(e)
        e = sum(es) / len(es)
        lo, hi = (mid, hi) if e > target else (lo, mid)
    lam = (lo + hi) / 2
    print(f"{key}: target_E={target} -> lambda={lam:.4f}", flush=True)
    return key, lam


def jobs_for(figure, cal_slots, seed):
    if figure in ("cache", "cache_lru"):
        rule = "lu" if figure == "cache" else "lru"
        # run_r11_cache_matched.py: one lambda per (capacity, arm) at a common realised
        # energy, under the LU retention the short paper's fig:cache plots.
        return [(f"{figure}:{x}:{arm}", TARGET_ENERGY_CACHE, cal_slots, seed,
                 dict(cacheSize=x, cachePolicy=rule))
                for x in CACHE_X for arm in ("proposed", "fresh")]
    if figure == "mcrank":
        # run_supplemental.py: one lambda per (budget level, arm) at that level's energy.
        return [(f"mcrank:{lvl}:{arm}", e, cal_slots, seed, dict(cacheSize=10))
                for lvl, e in BUDGET_LEVELS.items() for arm in ("proposed", "fresh")]
    if figure == "nominal":
        # harness.LAM_FIXED: the price every fixed-lambda sweep holds, bisected once at the
        # nominal point to the nominal energy target.
        return [(f"nominal:{NOMINAL_ENERGY}:{arm}", NOMINAL_ENERGY, cal_slots, seed,
                 dict(cacheSize=10)) for arm in ("proposed", "fresh")]
    if figure == "case1_energy":
        # fig:case1, energy row: one lambda per (energy target, arm), store = catalogue.
        return [(f"case1_energy:{x}:{arm}", x, cal_slots, seed, FIGURES[figure]["overrides"](x))
                for x in ENERGY_X for arm in ("proposed", "fresh")]
    if figure == "energy":
        # fig:energy: one lambda per (energy target, arm).
        return [(f"energy:{x}:{arm}", x, cal_slots, seed, dict(cacheSize=10))
                for x in ENERGY_X for arm in ("proposed", "fresh")]
    if figure in FIGURES and FIGURES[figure]["lam"] == "calibrated" and figure in MATCHED:
        # the energy-matched sweeps: one lambda per (point, arm) at the nominal energy, under
        # exactly the overrides run_grid.py runs the point with.
        target = FIGURES[figure].get("target", NOMINAL_ENERGY)
        return [(f"{figure}:{x}:{arm}", target, cal_slots, seed, FIGURES[figure]["overrides"](x))
                for x in FIGURES[figure]["xs"] for arm in ("proposed", "fresh")]
    raise SystemExit(f"{figure!r} holds lambda fixed (harness.LAM_FIXED); nothing to calibrate")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("figures", nargs="+", choices=["nominal", "energy", "case1_energy", "cache", "cache_lru", "mcrank", *MATCHED])
    ap.add_argument("--calSlots", type=int, default=8000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=18)
    a = ap.parse_args()

    table = json.loads(LAMBDA_JSON.read_text()) if LAMBDA_JSON.exists() else {}
    jobs = [j for f in a.figures for j in jobs_for(f, a.calSlots, a.seed) if j[0] not in table]
    print(f"{len(jobs)} lambdas to calibrate ({len(table)} already known)")
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for key, lam in pool.map(calibrate_one, jobs):
            table[key] = lam
            LAMBDA_JSON.write_text(json.dumps(table, indent=2, sort_keys=True))
    print(f"wrote {LAMBDA_JSON} ({len(table)} entries)")


if __name__ == "__main__":
    main()
