"""Popularity-link correlation axis -- ndnSIM port of experiments/run_r41_link_popularity.py.

The drawn link qualities are re-assigned over popularity ranks with correlation kappa
(--linkPopCorr): -1 puts the most popular content behind the worst links, +1 behind the best,
0 is the uncorrelated world every other figure uses. Only the assignment changes; d_i, phases,
demand and traffic seeds are the same across kappa, so each column compares the same
populations.

Protocol is run_worlds.py's: 20 populations x 3 traffic seeds, PreFACE and FRESH each bisected
to NOMINAL_ENERGY per (world, kappa); LA runs its own rule. kappa = 0 for PreFACE and FRESH is
tab:worlds' nominal configuration (worlds_runs.csv / worlds_lambda.json, sim-v7/v8, whose
PrefaceStrategy rows sim-v9 reproduces bit for bit), so it is not re-run here.

    PREFACE_BIN=$PWD/bin/sim-v9/ns3.35-ndn-preface-simulation-optimized \
        python3 run_linkcorr.py --workers 54
"""
from __future__ import annotations

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor, as_completed

from harness import OUT, flags_for, run_sim
from spec import NOMINAL_ENERGY

WORLDS = list(range(1, 21))
SEEDS = [1, 2, 3]
KAPPAS = [-1.0, -0.5, 0.0, 0.5, 1.0]
ARMS = ("proposed", "fresh", "la")
CAL_SLOTS = 4000
RUNS_CSV = OUT / "linkcorr_runs.csv"
LAM_JSON = OUT / "linkcorr_lambda.json"
WORLDS_LAM = OUT / "worlds_lambda.json"
KEYS = ["world", "kappa", "arm", "seed", "lam", "rc", "wall_s", "issued", "served", "hits",
        "SAT", "HR", "J", "RToF", "energy_spent", "mean_delay_slots", "probes",
        "probe_successes", "mean_energy_per_slot", "error"]


def reused(kappa, arm):
    return kappa == 0.0 and arm != "la"


def calibrate(job):
    world, arm, kappa = job
    lo, hi = 0.0, 200.0
    for _ in range(14):
        mid = (lo + hi) / 2
        f = flags_for(arm, mid, 1, world=world, linkPopCorr=kappa)
        f["nSlots"] = CAL_SLOTS
        e = run_sim(f).get("mean_energy_per_slot", float("nan"))
        if e != e:
            raise RuntimeError(f"world {world} {arm} kappa {kappa}: calibration run failed")
        lo, hi = (mid, hi) if e > NOMINAL_ENERGY else (lo, mid)
    lam = (lo + hi) / 2
    print(f"world {world} {arm} kappa {kappa:+.1f}: lambda={lam:.4f}", flush=True)
    return f"{world}:{arm}:{kappa}", lam


def run_one(job):
    world, kappa, arm, seed, lam = job
    row = dict(world=world, kappa=kappa, arm=arm, seed=seed, lam=round(lam, 6))
    row.update(run_sim(flags_for(arm, lam, seed, world=world, linkPopCorr=kappa)))
    print(f"[w{world} k{kappa:+.1f} {arm} s{seed}] rc={row['rc']} SAT={row.get('SAT')}", flush=True)
    return row


def done_keys():
    if not RUNS_CSV.exists():
        return set()
    with open(RUNS_CSV) as f:
        return {(r["world"], r["kappa"], r["arm"], r["seed"])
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
    ap.add_argument("--workers", type=int, default=54)
    a = ap.parse_args()

    lam = json.loads(LAM_JSON.read_text()) if LAM_JSON.exists() else {}
    cal_jobs = [(w, arm, k) for w in WORLDS for arm in ("proposed", "fresh") for k in KAPPAS
                if k != 0.0 and f"{w}:{arm}:{k}" not in lam]
    print(f"calibrating {len(cal_jobs)} lambdas ({len(lam)} known)", flush=True)
    if cal_jobs:
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            for k, v in pool.map(calibrate, cal_jobs):
                lam[k] = v
                LAM_JSON.write_text(json.dumps(lam, indent=2, sort_keys=True))

    wlam = json.loads(WORLDS_LAM.read_text())
    done = done_keys()
    jobs = []
    for w in WORLDS:
        for k in KAPPAS:
            for arm in ARMS:
                if reused(k, arm):
                    continue
                l = 2.0 if arm == "la" else lam[f"{w}:{arm}:{k}"]
                for s in SEEDS:
                    if (str(w), str(k), arm, str(s)) not in done:
                        jobs.append((w, k, arm, s, l))
    print(f"{len(jobs)} runs to do ({len(done)} already complete)", flush=True)
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futs = [pool.submit(run_one, j) for j in jobs]
        for i, f in enumerate(as_completed(futs), 1):
            append(f.result())
            if i % 50 == 0:
                print(f"--- {i}/{len(jobs)}", flush=True)
    print(f"wrote {RUNS_CSV}  (kappa=0 PreFACE/FRESH: worlds_runs.csv nominal, "
          f"lambdas {WORLDS_LAM.name})", flush=True)
    print("=== LINKCORR COMPLETE ===", flush=True)


if __name__ == "__main__":
    main()
