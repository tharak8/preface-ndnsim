"""Section X-K at packet level: the policy under its own online estimators.

Until now Section X-K was the one results section that was not ndnSIM output -- the
estimators of Section VII lived only in the slotted implementation. They are now part of
PrefaceStrategy (`--estimated`), together with Remark 9's two remedies (`--beliefFloor`,
`--explore`) and the projected dual descent that maintains the price (`--dualStep`,
`--dualTarget`). This sweep runs them.

Four configurations per arm, which is what the section's claims need:

  oracle              d_i, n_i, rho_c registered by the scenario; the rest of the paper
  estimated           the same rule on its own estimates, price held fixed
  estimated+explore   plus epsilon-exploration, Remark 9's second remedy
  estimated+dual      plus the online controller, which is the configuration a deployment
                      would actually run: nothing registered, price maintained from the
                      realized energy deficit

Both arms throughout, because the comparison M1 turns on is PreFACE against FRESH with *both*
self-configuring and *both* explored -- withholding the remedy from the baseline is the
asymmetry the equal-energy protocol exists to avoid.

Horizon is the standard 20000 slots, not the 500000 of the slotted study. The estimates have
not fully converged there, so these are the packet-level cross-check at the protocol the rest
of the paper uses, and the long-horizon asymptote stays the slotted implementation's.

    python3 run_learned.py --workers 24
"""
from __future__ import annotations

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor, as_completed

from harness import LAM_FIXED, OUT, SEEDS, flags_for, run_sim

NSLOTS = 20000
from spec import NOMINAL_ENERGY
TARGET = NOMINAL_ENERGY  # probes/minislot, the matched-energy target the rest of the paper uses
EXPLORE = 0.02           # epsilon; charged like any other probe, so it shows up in energy
FLOOR = 0.2              # belief floor, Remark 9's first remedy
DUAL_STEP = 0.01
COVERAGE = 1.0           # information bonus weight; see CONFIGS
ARMS = ("proposed", "fresh")

# name -> extra flags. The oracle row is the control: it must reproduce the main sweeps.
CONFIGS = {
    "oracle": {},
    "estimated": dict(estimated="true"),
    "estimated_explore": dict(estimated="true", explore=EXPLORE, beliefFloor=FLOOR),
    "estimated_dual": dict(estimated="true", explore=EXPLORE, beliefFloor=FLOOR,
                           dualStep=DUAL_STEP, dualTarget=TARGET),
    # Remark 9's third remedy, priced into the index. COVERAGE = 1 is the principled value:
    # a never-observed producer is admitted at exactly zero net gain, so it takes a slot only
    # when nothing better wants one.
    #
    # The weight w is swept, not fixed. It buys hit rate with delivered freshness, so it is a
    # deployment parameter with a characterized cost -- the same kind of object as the demand
    # floor f -- and Section XI-B reports the frontier rather than a single setting. w = 0 is
    # the estimated_dual row above, so these four configs plus that one give five points.
    "estimated_floor": dict(estimated="true", explore=EXPLORE, beliefFloor=FLOOR,
                            dualStep=DUAL_STEP, dualTarget=TARGET, coverage=COVERAGE),
    "estimated_floor_quarter": dict(estimated="true", explore=EXPLORE, beliefFloor=FLOOR,
                                    dualStep=DUAL_STEP, dualTarget=TARGET,
                                    coverage=COVERAGE * 0.25),
    "estimated_floor_half": dict(estimated="true", explore=EXPLORE, beliefFloor=FLOOR,
                                 dualStep=DUAL_STEP, dualTarget=TARGET,
                                 coverage=COVERAGE * 0.5),
    "estimated_floor_threequarter": dict(estimated="true", explore=EXPLORE, beliefFloor=FLOOR,
                                         dualStep=DUAL_STEP, dualTarget=TARGET,
                                         coverage=COVERAGE * 0.75),
}

import os
# LEARNED_TAG writes a separate campaign (e.g. "v14": the joint EM link estimator and CS-hit
# demand counting of 2026-12-19) next to the original, which stays untouched.
_TAG = os.environ.get("LEARNED_TAG", "")
RUNS_CSV = OUT / "learned" / (f"learned_{_TAG}_runs.csv" if _TAG else "learned_runs.csv")
KEYS = ["config", "arm", "lam", "seed", "rc", "wall_s", "issued", "served", "hits",
        "SAT", "HR", "J", "RToF", "energy_spent", "mean_energy_per_slot", "probes",
        "probe_successes", "mean_delay_slots", "episodes_started", "episodes_gave_up",
        "pit_detached_erases", "error"]


def one(job):
    config, arm, seed = job
    lam = LAM_FIXED[arm]
    f = flags_for(arm, lam, seed, nSlots=NSLOTS, **CONFIGS[config])
    row = dict(config=config, arm=arm, lam=lam, seed=seed)
    row.update(run_sim(f))
    print(f"[{config:18} {arm:8} s{seed}] rc={row['rc']} SAT={row.get('SAT')} "
          f"E={row.get('mean_energy_per_slot')}", flush=True)
    return row


def load_done():
    if not RUNS_CSV.exists():
        return set(), []
    rows = list(csv.DictReader(open(RUNS_CSV)))
    done = {(r["config"], r["arm"], int(r["seed"])) for r in rows if r["rc"] == "0"}
    return done, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--configs", nargs="+", default=list(CONFIGS))
    a = ap.parse_args()

    RUNS_CSV.parent.mkdir(parents=True, exist_ok=True)
    done, rows = load_done()
    seeds = SEEDS[:a.seeds]
    jobs = [(c, arm, s) for c in a.configs for arm in ARMS for s in seeds
            if (c, arm, s) not in done]
    print(f"{len(jobs)} runs to do, {len(done)} already complete", flush=True)

    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for fu in as_completed([pool.submit(one, j) for j in jobs]):
            rows.append(fu.result())
            with open(RUNS_CSV, "w", newline="") as f:   # rewrite each time: resumable
                w = csv.DictWriter(f, fieldnames=KEYS, extrasaction="ignore")
                w.writeheader(); w.writerows(rows)
    print(f"wrote {RUNS_CSV} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
