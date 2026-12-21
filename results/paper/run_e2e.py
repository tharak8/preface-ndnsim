"""End-to-end check: PreFACE's full router (index + CALU) against FRESH with a stock cache.

The paper's forwarding comparisons hold the Content Store rule at LRU or LU for both arms, and
its retention suite holds forwarding at PreFACE; no run puts PreFACE's own forwarding and
eviction together against FRESH. This campaign does, at the nominal point over the same 20
producer populations as tab:worlds:

  arm/cache            role
  proposed/calu        PreFACE as designed (index + CALU)
  proposed/lu          PreFACE with LU (the paper's quoted headline configuration)
  fresh/lu             FRESH with the popularity-freshness utility
  fresh/lru            FRESH with NFD's default store

Each (world, arm, cache) is calibrated to the nominal realised energy on its own, so the cells
are energy-matched exactly as tab:worlds is; 3 traffic seeds per cell.

    PREFACE_BIN=$PWD/bin/sim-v13/ns3.35-ndn-preface-simulation-optimized \
        python3 run_e2e.py --workers 50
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
CELLS = [("proposed", "calu"), ("proposed", "lu"), ("fresh", "lu"), ("fresh", "lru")]
CAL_SLOTS = 4000
RUNS_CSV = OUT / "e2e_runs.csv"
LAM_JSON = OUT / "e2e_lambda.json"
KEYS = ["world", "arm", "cache", "seed", "lam", "rc", "wall_s", "issued", "served", "hits",
        "SAT", "HR", "J", "RToF", "energy_spent", "mean_delay_slots", "probes",
        "probe_successes", "mean_energy_per_slot", "error"]


def key(world, arm, cache):
    return f"{world}:{arm}:{cache}"


def calibrate(job):
    world, arm, cache = job
    lo, hi = 0.0, 200.0
    for _ in range(14):
        mid = (lo + hi) / 2
        f = flags_for(arm, mid, 1, world=world, cachePolicy=cache)
        f["nSlots"] = CAL_SLOTS
        e = run_sim(f).get("mean_energy_per_slot", float("nan"))
        if e != e:
            raise RuntimeError(f"world {world} {arm}/{cache}: calibration run failed")
        lo, hi = (mid, hi) if e > NOMINAL_ENERGY else (lo, mid)
    lam = (lo + hi) / 2
    print(f"world {world} {arm}/{cache}: lambda={lam:.4f}", flush=True)
    return key(world, arm, cache), lam


def run_one(job):
    world, arm, cache, seed, lam = job
    row = dict(world=world, arm=arm, cache=cache, seed=seed, lam=round(lam, 6))
    row.update(run_sim(flags_for(arm, lam, seed, world=world, cachePolicy=cache)))
    print(f"[w{world} {arm}/{cache} s{seed}] rc={row['rc']} SAT={row.get('SAT')} "
          f"E={row.get('mean_energy_per_slot')}", flush=True)
    return row


def done_keys():
    if not RUNS_CSV.exists():
        return set()
    with open(RUNS_CSV) as f:
        return {(r["world"], r["arm"], r["cache"], r["seed"])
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
    ap.add_argument("--workers", type=int, default=50)
    a = ap.parse_args()

    lam = json.loads(LAM_JSON.read_text()) if LAM_JSON.exists() else {}
    cal = [(w, arm, c) for w in WORLDS for arm, c in CELLS if key(w, arm, c) not in lam]
    print(f"calibrating {len(cal)} lambdas ({len(lam)} known)", flush=True)
    if cal:
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            for k, v in pool.map(calibrate, cal):
                lam[k] = v
                LAM_JSON.write_text(json.dumps(lam, indent=2, sort_keys=True))

    done = done_keys()
    jobs = [(w, arm, c, s, lam[key(w, arm, c)]) for w in WORLDS for arm, c in CELLS
            for s in SEEDS if (str(w), arm, c, str(s)) not in done]
    print(f"{len(jobs)} runs to do ({len(done)} already complete)", flush=True)
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futs = [pool.submit(run_one, j) for j in jobs]
        for i, f in enumerate(as_completed(futs), 1):
            append(f.result())
            if i % 20 == 0:
                print(f"--- {i}/{len(jobs)}", flush=True)
    print(f"wrote {RUNS_CSV}", flush=True)


if __name__ == "__main__":
    main()
