"""Re-match energy in run_caching_tdgrid.py's fig and calu grids.

Each rule's lambda was calibrated on seed 1 alone, and over 20 seeds some rules then sit several
percent off the target energy. For every (point, rule) whose 20-seed mean energy is more than
TOL off the target, this runs seeds 1-5 at a nudged lambda, takes the slope against the same
seeds at the old lambda (common random numbers), interpolates to the target and reruns all 20
seeds there; the rows are replaced in both runs CSVs (originals kept as *.pre-rematch.csv) and
the lambdas recorded under "rematched" in caching_tdgrid_lambda.json. Repeats up to --passes.

    PREFACE_BIN=... python3 rematch_tdgrid.py --workers 50
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import statistics as st
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import run_caching_tdgrid as g
from harness import OUT, run_sim

TOL = 1.5          # percent
PROBE_SEEDS = list(range(1, 6))
SEEDS = list(range(1, 21))
CSVS = {"fig": OUT / "caching_tdgrid_fig_runs.csv", "calu": OUT / "caching_tdgrid_calu_runs.csv"}
LAM_JSON = OUT / "caching_tdgrid_lambda.json"


def ptof(r):
    return (r["channel"], int(r["TD"]), int(r["C"]), float(r["z"]))


def read(path):
    return [r for r in csv.DictReader(open(path)) if r["rc"] == "0"]


def run(job):
    pt, rule, lam, seed = job
    row = dict(channel=pt[0], TD=pt[1], C=pt[2], z=pt[3], rule=rule, seed=seed, lam=round(lam, 6))
    row.update(run_sim(g.flags(pt, rule, lam, seed, g.horizon(pt[1], 20))))
    if row.get("rc") != 0 and str(row.get("rc")) != "0":
        raise RuntimeError(f"{g.key(pt)} {rule} s{seed} lam={lam}: rc={row.get('rc')}")
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=50)
    ap.add_argument("--passes", type=int, default=2)
    a = ap.parse_args()
    state = json.loads(LAM_JSON.read_text())
    targets = state["targets"]
    remat = state.setdefault("rematched", {})
    for name, path in CSVS.items():
        bak = path.with_suffix(".pre-rematch.csv")
        if not bak.exists():
            shutil.copy(path, bak)

    for pss in range(a.passes):
        rows = {n: read(p) for n, p in CSVS.items()}
        cur = defaultdict(dict)                       # (pt, rule) -> seed -> row
        for n in CSVS:
            for r in rows[n]:
                cur[(ptof(r), r["rule"])][int(r["seed"])] = r
        off = []
        for (pt, rule), by in cur.items():
            t = targets[g.key(pt)]
            e = st.mean(float(r["mean_energy_per_slot"]) for r in by.values())
            if abs(100 * (e - t) / t) > TOL:
                off.append((pt, rule, float(next(iter(by.values()))["lam"]), t, by))
        print(f"pass {pss + 1}: {len(off)} (point, rule) pairs off target by more than {TOL}%",
              flush=True)
        if not off:
            break
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            # 1. probe at a nudged lambda (energy falls in lambda)
            probes = {}
            for pt, rule, lam, t, by in off:
                e1 = st.mean(float(by[s]["mean_energy_per_slot"]) for s in PROBE_SEEDS)
                probes[(pt, rule)] = lam * (1.15 if e1 > t else 0.85) if lam > 0 else 0.01
            jobs = [(pt, rule, probes[(pt, rule)], s) for pt, rule, *_ in off for s in PROBE_SEEDS]
            e2 = defaultdict(list)
            for row in pool.map(run, jobs):
                e2[(ptof({k: str(v) for k, v in row.items()}), row["rule"])].append(
                    float(row["mean_energy_per_slot"]))
            # 2. interpolate to the target on the same seeds; 3. all seeds there
            new = {}
            for pt, rule, lam, t, by in off:
                e1 = st.mean(float(by[s]["mean_energy_per_slot"]) for s in PROBE_SEEDS)
                l2, E2 = probes[(pt, rule)], st.mean(e2[(pt, rule)])
                # the 20-seed offset carries over: aim the 5-seed mean at t + (e1 - e20)
                e20 = st.mean(float(r["mean_energy_per_slot"]) for r in by.values())
                aim = t + (e1 - e20)
                if abs(E2 - e1) < 1e-9:
                    lstar = l2
                else:
                    lstar = lam + (aim - e1) * (l2 - lam) / (E2 - e1)
                new[(pt, rule)] = max(0.0, min(lstar, 3 * max(lam, l2)))
                print(f"  {g.key(pt)} {rule}: lam {lam:.5f} -> {new[(pt, rule)]:.5f} "
                      f"(E {e20:.4f} vs target {t:.4f})", flush=True)
            jobs = [(pt, rule, new[(pt, rule)], s) for pt, rule, *_ in off for s in SEEDS]
            fresh = defaultdict(list)
            for i, row in enumerate(pool.map(run, jobs), 1):
                fresh[(row["channel"], int(row["TD"]), int(row["C"]), float(row["z"]),
                       row["rule"])].append(row)
                if i % 100 == 0:
                    print(f"--- {i}/{len(jobs)}", flush=True)
        for (pt, rule), lam in new.items():
            remat[f"{g.key(pt)}:{rule}"] = lam
        LAM_JSON.write_text(json.dumps(state, indent=2, sort_keys=True))
        # replace the pairs' rows in every CSV that holds the point
        for n, path in CSVS.items():
            keep, have = [], set()
            for r in csv.DictReader(open(path)):
                k = ptof(r) + (r["rule"],)
                if k in fresh:
                    have.add(k)
                    continue
                keep.append(r)
            for k in have:
                keep += [dict(row, grid=n) for row in fresh[k]]
            with open(path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=g.KEYS, extrasaction="ignore")
                w.writeheader()
                w.writerows(keep)
            print(f"  {path.name}: replaced {len(have)} pairs", flush=True)


if __name__ == "__main__":
    main()
