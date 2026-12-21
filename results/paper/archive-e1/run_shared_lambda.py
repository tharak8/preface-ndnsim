"""Both arms at PreFACE's own price, for the shared-price comparison of Section VI.

At matched realized energy FRESH needs a far higher price than PreFACE. Holding both arms at
PreFACE's nominal price instead shows what that difference does: FRESH, which drops the demand
weight, clears the bar on more probes and overspends. make_numbers.py reads the result as the
\\prefaceNsharedLam* macros.

    python3 run_shared_lambda.py --workers 20
"""
from __future__ import annotations

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor, as_completed

from harness import LAM_FIXED, OUT, SEEDS, flags_for, run_sim

ARMS = ("proposed", "fresh")
LAM = LAM_FIXED["proposed"]
RUNS_CSV = OUT / "shared_lambda.csv"
KEYS = ["arm", "seed", "lam", "rc", "wall_s", "issued", "served", "hits", "SAT", "HR", "J",
        "RToF", "mean_energy_per_slot", "probes", "error"]


def one(job):
    arm, seed = job
    row = dict(arm=arm, seed=seed, lam=LAM)
    row.update(run_sim(flags_for(arm, LAM, seed)))
    print(f"[{arm:8} s{seed}] rc={row['rc']} SAT={row.get('SAT')} "
          f"E={row.get('mean_energy_per_slot')}", flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=20)
    a = ap.parse_args()

    done, rows = set(), []
    if RUNS_CSV.exists():
        rows = list(csv.DictReader(open(RUNS_CSV)))
        done = {(r["arm"], int(r["seed"])) for r in rows if r["rc"] == "0"}
    jobs = [(arm, s) for arm in ARMS for s in SEEDS if (arm, s) not in done]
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
