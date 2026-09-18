"""Deadline-conditioned satisfaction at the nominal point, for tab:headline.

The headline table puts PreFACE's SAT against BestRoute's on the first results line a reader
sees, and the referee's §3.4 objection is that 0.517 against 0.972 anchors before the reader
reaches the reversal in §X-E. The fix is to carry SAT_D as a column, which needs the metric for
all four policies at the nominal point.

curves_runs.csv already has it for PreFACE, LA and BestRoute -- they are arms of the frontier
sweep. FRESH is not, so this runs the nominal configuration for the three strategy arms with
the current binary, which reports SATd. Fifteen runs.

    python3 run_nominal_satd.py --workers 15
"""
from __future__ import annotations

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor, as_completed

from harness import LAM_FIXED, OUT, SEEDS, flags_for, run_sim

ARMS = ("proposed", "fresh", "la")
RUNS_CSV = OUT / "nominal_satd.csv"
KEYS = ["arm", "seed", "lam", "rc", "wall_s", "issued", "served", "hits", "SAT", "SATd",
        "served_in_time", "HR", "J", "RToF", "mean_energy_per_slot", "mean_delay_slots",
        "probes", "error"]


def one(job):
    arm, seed = job
    lam = LAM_FIXED[arm]
    # The nominal point is the energy sweep at B = 5, which harness.BASE already encodes.
    row = dict(arm=arm, seed=seed, lam=lam)
    row.update(run_sim(flags_for(arm, lam, seed)))
    print(f"[{arm:8} s{seed}] rc={row['rc']} SAT={row.get('SAT')} SATd={row.get('SATd')}",
          flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=15)
    ap.add_argument("--seeds", type=int, default=5)
    a = ap.parse_args()

    done, rows = set(), []
    if RUNS_CSV.exists():
        rows = list(csv.DictReader(open(RUNS_CSV)))
        done = {(r["arm"], int(r["seed"])) for r in rows if r["rc"] == "0"}
    jobs = [(arm, s) for arm in ARMS for s in SEEDS[:a.seeds] if (arm, s) not in done]
    print(f"{len(jobs)} runs to do, {len(done)} already complete", flush=True)

    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for fu in as_completed([pool.submit(one, j) for j in jobs]):
            rows.append(fu.result())
            with open(RUNS_CSV, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=KEYS, extrasaction="ignore")
                w.writeheader(); w.writerows(rows)
    print(f"wrote {RUNS_CSV} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
