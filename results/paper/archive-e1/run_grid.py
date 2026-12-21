"""Resumable ndnSIM sweep for PreFACE.tex's figures -> results/paper/runs.csv.

One row per run, long format; make_paper_csvs.py pivots it into the paper's data/*.csv.
Re-running skips any (figure, X, arm, seed) that already has a successful row, so an
interrupted sweep resumes where it stopped.

    python3 calibrate.py cache mcrank      # only the figures whose lambda is bisected
    python3 run_grid.py energy producers cache mcrank --workers 24
"""
from __future__ import annotations

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from harness import LAM_FIXED, OUT, PRICELESS_ARMS, SEEDS, WORLD_SEEDS, flags_for, run_sim
from spec import FIGURES, arms_of

RUNS_CSV = OUT / "runs.csv"
MCRANK_DIR = OUT / "mcrank"
KEYS = ["figure", "X", "arm", "seed", "lam", "rc", "wall_s", "issued", "served", "hits",
        "SAT", "HR", "J", "RToF", "energy_spent", "mean_delay_slots", "probes",
        "probe_successes", "mean_energy_per_slot", "episodes_started", "episodes_fetched",
        "episodes_gave_up", "episodes_expired", "error",
        # in-time satisfaction: BestRoute serves stale requests after their period (make_paper_csvs)
        "SATd", "served_in_time"]


def lam_for(figure: str, x, arm: str, table: dict) -> float:
    if FIGURES[figure]["lam"] == "fixed":
        return LAM_FIXED[arm]
    # the world-averaged mcrank reuses the lambda calibrated for mcrank on the base world,
    # exactly as expected_M does
    key = f"{'mcrank' if figure == 'mcrank_worlds' else figure}:{x}:{arm}"
    if key not in table:
        raise SystemExit(f"no calibrated lambda for {key} -- run calibrate.py {figure} first")
    return table[key]


def run_one(job):
    figure, x, arm, seed, lam, nslots = job
    over = dict(FIGURES[figure]["overrides"](x))
    if FIGURES[figure].get("seed_axis") == "world":
        # the seed indexes the producer population; the traffic realisation is held fixed
        flags = flags_for(arm, lam, 1, world=seed, **over)
    else:
        flags = flags_for(arm, lam, seed, **over)
    if nslots is not None:
        flags["nSlots"] = nslots
    if figure.startswith("mcrank"):
        # per-producer probe counts; averaged over seeds into the rank curve
        d = OUT / figure
        d.mkdir(parents=True, exist_ok=True)
        flags["probeCountFile"] = str(d / f"{x}_{arm}_s{seed}.txt")
    row = dict(figure=figure, X=x, arm=arm, seed=seed, lam=round(lam, 6))
    row.update(run_sim(flags))
    print(f"[{figure} X={x} {arm} s{seed}] rc={row['rc']} SAT={row.get('SAT')} "
          f"E={row.get('mean_energy_per_slot')} ({row['wall_s']}s)", flush=True)
    return row


def done_keys() -> set:
    if not RUNS_CSV.exists():
        return set()
    with open(RUNS_CSV) as f:
        return {(r["figure"], r["X"], r["arm"], r["seed"])
                for r in csv.DictReader(f) if r["rc"] == "0"}


def append(row):
    new = not RUNS_CSV.exists()
    with open(RUNS_CSV, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=KEYS, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerow(row)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("figures", nargs="+", choices=list(FIGURES))
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--nSlots", type=int, default=None, help="override the horizon (smoke tests)")
    ap.add_argument("--arms", nargs="+", default=None,
                    help="restrict to these arms (default: every arm the figure needs). Use "
                         "this to run an arm whose binary support landed later, without "
                         "re-running the arms already swept.")
    a = ap.parse_args()

    lam_table = json.loads((OUT / "lambda.json").read_text()) if (OUT / "lambda.json").exists() else {}
    done = done_keys()
    jobs = []
    for fig in a.figures:
        for x in FIGURES[fig]["xs"]:
            for arm in (a.arms if a.arms else arms_of(fig)):
                if a.arms and arm not in arms_of(fig):
                    continue
                # LA and the NFD strategies ignore lambda entirely, so they need no calibrated
                # entry even on the figures whose other arms have one.
                lam = LAM_FIXED[arm] if arm in PRICELESS_ARMS else lam_for(fig, x, arm, lam_table)
                seeds = WORLD_SEEDS if FIGURES[fig].get("seed_axis") == "world" else SEEDS
                for s in seeds:
                    if (fig, str(x), arm, str(s)) not in done:
                        jobs.append((fig, x, arm, s, lam, a.nSlots))
    print(f"{len(jobs)} runs to do ({len(done)} already complete)")

    # as_completed, not map: a row is written the moment its run finishes, so a sweep
    # interrupted after N hours resumes having kept all N hours of work.
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futures = [pool.submit(run_one, j) for j in jobs]
        for i, fut in enumerate(as_completed(futures), 1):
            append(fut.result())
            if i % 25 == 0:
                print(f"--- {i}/{len(jobs)} done", flush=True)
    print(f"wrote {RUNS_CSV}")


if __name__ == "__main__":
    main()
