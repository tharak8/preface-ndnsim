"""Explore the Zipf skew s for the retention rules (CALU vs LU and rivals).

Same protocol as run_caching_explore.py; the grid is channel range x skew at N=100. The
column is still called xi in the CSV so analyze_caching_xi.py reads it unchanged; it holds s.

Original notes:

A coarse grid over nProducers x (linkLow, linkHigh) at two representative points of
fig:retention -- the capacity row (R_D = T_D, C_H = 3) and the channel row (R_D = 10 T_D,
C_H = 6). Every rule is calibrated to matched realised energy exactly as run_caching.py does,
with fewer seeds. The whole grid is reported in the paper beside the operating point chosen
from it, so the choice is disclosed rather than hidden.

    PREFACE_BIN=$PWD/bin/sim-v9/ns3.35-ndn-preface-simulation-optimized \
        python3 run_caching_explore.py --workers 54
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
from concurrent.futures import ProcessPoolExecutor, as_completed

from harness import OUT, run_sim
from run_caching import BASE, FIXED_LAM, RULES, WORLD

N_PRODUCERS = [100]
XIS = [0.0, 0.2, 0.4, 0.6]
CHANNELS = [(0.01, 0.8), (0.5, 0.95)]
POINTS = {"cap": dict(cacheSize=3, rdSlots=0), "link": dict(cacheSize=6)}
SEEDS = list(range(1, 6))
CAL_SLOTS = 4000
CAL_ITERS = 12
RUNS_CSV = OUT / "caching_skew_runs.csv"
LAM_JSON = OUT / "caching_skew_lambda.json"
KEYS = ["xi", "lo", "hi", "point", "rule", "seed", "lam", "rc", "wall_s", "issued", "served",
        "hits", "SAT", "HR", "J", "RToF", "mean_energy_per_slot", "error"]


def cells():
    return [(x, lo, hi, p) for x in XIS for lo, hi in CHANNELS for p in POINTS]


def key(cell, rule=None):
    n, lo, hi, p = cell
    return f"{n}:{lo}:{hi}:{p}" + (f":{rule}" if rule else "")


def flags(cell, rule, lam, seed, slots=None):
    x, lo, hi, p = cell
    f = dict(BASE)
    f.update(POINTS[p])
    f.update(zipfS=x, linkLow=lo, linkHigh=hi, cachePolicy=rule, worldSeed=WORLD,
             trafficSeed=seed, rngRun=seed, demandWeighted="true")
    f["lambda"] = lam
    if slots:
        f["nSlots"] = slots
    return f


def target_run(job):
    cell, seed = job
    return key(cell), run_sim(flags(cell, "lu", FIXED_LAM, seed)).get("mean_energy_per_slot",
                                                                         float("nan"))


def calibrate(job):
    cell, rule, target = job
    lo, hi = 0.0, 2.0
    for _ in range(CAL_ITERS):
        mid = (lo + hi) / 2
        e = run_sim(flags(cell, rule, mid, 1, CAL_SLOTS)).get("mean_energy_per_slot", float("nan"))
        if e != e:
            raise RuntimeError(f"{key(cell, rule)}: calibration run failed")
        lo, hi = (mid, hi) if e > target else (lo, mid)
    print(f"{key(cell, rule)}: target={target:.4f} lambda={(lo + hi) / 2:.5f}", flush=True)
    return key(cell, rule), (lo + hi) / 2


def run_one(job):
    cell, rule, seed, lam = job
    x, lo, hi, p = cell
    row = dict(xi=x, lo=lo, hi=hi, point=p, rule=rule, seed=seed, lam=round(lam, 6))
    row.update(run_sim(flags(cell, rule, lam, seed)))
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=54)
    a = ap.parse_args()
    state = json.loads(LAM_JSON.read_text()) if LAM_JSON.exists() else {}
    targets, lams = state.get("targets", {}), state.get("lambdas", {})

    def save():
        LAM_JSON.write_text(json.dumps({"targets": targets, "lambdas": lams}, indent=2))

    need = [(c, s) for c in cells() for s in SEEDS if key(c) not in targets]
    if need:
        acc = {}
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            for k, e in pool.map(target_run, need):
                acc.setdefault(k, []).append(e)
        for k, es in acc.items():
            targets[k] = st.mean(v for v in es if v == v)
        save()
        print(f"targets done ({len(targets)})", flush=True)

    cal = [(c, r, targets[key(c)]) for c in cells() for r in RULES if key(c, r) not in lams]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for k, v in pool.map(calibrate, cal):
            lams[k] = v
            save()

    done = set()
    if RUNS_CSV.exists():
        done = {(r["xi"], r["lo"], r["hi"], r["point"], r["rule"], r["seed"])
                for r in csv.DictReader(open(RUNS_CSV)) if r["rc"] == "0"}
    jobs = [(c, r, s, lams[key(c, r)]) for c in cells() for r in RULES for s in SEEDS
            if tuple(map(str, (*c, r, s))) not in done]
    print(f"{len(jobs)} runs", flush=True)
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futs = [pool.submit(run_one, j) for j in jobs]
        for i, fu in enumerate(as_completed(futs), 1):
            row = fu.result()
            new = not RUNS_CSV.exists()
            with open(RUNS_CSV, "a", newline="") as f:
                w = csv.DictWriter(f, fieldnames=KEYS, extrasaction="ignore")
                if new:
                    w.writeheader()
                w.writerow(row)
            if i % 50 == 0:
                print(f"--- {i}/{len(jobs)}", flush=True)
    print("=== EXPLORE COMPLETE ===", flush=True)


if __name__ == "__main__":
    main()
