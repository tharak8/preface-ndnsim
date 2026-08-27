#!/usr/bin/env python3
"""Full paper-scale ndnSIM sweep: T_SLOTS=20000, 10 seeds, the exact grids
pacer_short.tex's fig:cache/energy/producers/mcrank use. ~520 base runs, parallelized
across worker processes; each crashed run (the pre-existing NFD PIT bug, see
docs/MACLARN.md) gets up to 4 retries with a different seed before being logged as a
permanent gap. Resumable: re-running this script skips any (figure,X,arm,seed) that
already has a successful row in full_sweeps.csv.

Raw per-run traces (rate-trace.txt alone is ~150-300MB at this scale) are deleted right
after parsing -- only the summary row (+ probe-counts.txt for the mcrank runs) survives.

Usage: python3 run_full_grid.py [--workers N]
"""
import argparse
import csv
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from pathlib import Path

BIN = Path("/Users/tharak/ndnSIM/ns-3/build/src/ndnSIM/examples/ns3.35-ndn-maclarn-simulation-debug")
OUT = Path("/Users/tharak/ndnSIM/results/matched_check_full")
RAW = OUT / "raw"
MCRANK_DIR = OUT / "mcrank_probe_counts"
STATE_CSV = OUT / "full_sweeps.csv"
KEYS = ["figure", "X", "arm", "seed", "attempt", "lam", "issued", "delivered", "SAT", "HR",
        "mean_delay_s", "probes", "probe_successes", "crashed", "wall_s"]

LAM_PROPOSED = 1.5930
LAM_FRESH = 12.2131
SEEDS = list(range(1, 11))
MAX_ATTEMPTS = 5
BASE = dict(nProducers=50, nConsumers=200, gamma=0.05, zipfS=0.8,
            slotMs=10, tdSlots=40, nSlots=20000, cacheSize=10, probeBudget=5)


def all_combos():
    combos = []
    for ch in [1, 2, 5, 10, 15, 20, 30, 50]:
        for arm in ("proposed", "fresh"):
            for seed in SEEDS:
                combos.append(("cache", ch, arm, seed, {"cacheSize": ch}))
    for b in [1, 2, 3, 4, 5, 7, 10]:
        for arm in ("proposed", "fresh"):
            for seed in SEEDS:
                combos.append(("energy", b, arm, seed, {"probeBudget": b, "cacheSize": 10}))
    for n in [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]:
        for arm in ("proposed", "fresh"):
            for seed in SEEDS:
                combos.append(("producers", n, arm, seed, {"nProducers": n, "cacheSize": 10}))
    for arm in ("proposed", "fresh"):
        for seed in SEEDS:
            combos.append(("mcrank", 10, arm, seed, {"cacheSize": 10}))
    return combos


def parse_run(d, args):
    def sumfield(path, typ, node_min, field):
        s = 0.0
        p = d / path
        if not p.exists():
            return 0.0
        with open(p) as fh:
            next(fh, None)
            for line in fh:
                cols = line.rstrip("\n").split("\t")
                if len(cols) < 9:
                    continue
                if cols[4] == typ and int(cols[1]) >= node_min:
                    s += float(cols[field])
        return s

    issued = sumfield("rate-trace.txt", "InInterests", args["nProducers"] + 1, 7)
    delivered = 0
    delays = []
    ap = d / "app-delays.txt"
    if ap.exists():
        with open(ap) as fh:
            next(fh, None)
            for line in fh:
                cols = line.rstrip("\n").split("\t")
                if len(cols) >= 6 and cols[4] == "FullDelay":
                    delivered += 1
                    delays.append(float(cols[5]))
    probes = successes = 0
    log = d / "run.log"
    if log.exists():
        for line in log.read_text(errors="replace").splitlines():
            if line.startswith("PROBE_TOTALS"):
                parts = dict(p.split("=") for p in line.split()[1:])
                probes, successes = int(parts["probes"]), int(parts["successes"])
    sat = delivered / issued if issued else float("nan")
    hits = delivered - successes
    hr = hits / issued if issued else float("nan")
    mean_delay = sum(delays) / len(delays) if delays else float("nan")
    return dict(issued=issued, delivered=delivered, SAT=sat, HR=hr, mean_delay_s=mean_delay,
                probes=probes, probe_successes=successes)


def run_attempt(figure, X, arm, seed, attempt, extra):
    """Runs in a worker process. Returns one result row (crashed True/False)."""
    tag = f"{figure}_{X}_{arm}_s{seed}_a{attempt}"
    d = RAW / tag
    d.mkdir(parents=True, exist_ok=True)
    args = dict(BASE)
    args.update(extra)
    lam = LAM_PROPOSED if arm == "proposed" else LAM_FRESH
    dw = "true" if arm == "proposed" else "false"
    # attempt>1 uses a disjoint rng-run range so a retry is a genuinely independent draw,
    # not the same crash replaying
    rng_run = seed if attempt == 1 else seed + 1000 * attempt
    probe_file = MCRANK_DIR / f"{arm}_seed{seed}.txt" if figure == "mcrank" else None
    cmd = [str(BIN)]
    for k, v in args.items():
        cmd.append(f"--{k}={v}")
    cmd += [f"--lambda={lam}", f"--demandWeighted={dw}", f"--rngRun={rng_run}"]
    if probe_file is not None:
        cmd.append(f"--probeCountFile={probe_file.resolve()}")
        MCRANK_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with open(d / "run.log", "w") as f:
        rc = subprocess.run(cmd, cwd=d, stdout=f, stderr=subprocess.STDOUT).returncode
    wall = time.time() - t0
    row = dict(figure=figure, X=X, arm=arm, seed=seed, attempt=attempt, lam=lam,
               crashed=(rc != 0), wall_s=round(wall, 1))
    row.update(parse_run(d, args))
    shutil.rmtree(d, ignore_errors=True)  # rate-trace.txt alone can be 150-300MB; don't keep it
    return row


def already_done(existing):
    """Set of (figure,X,arm,seed) that already have a successful row."""
    return {(r["figure"], r["X"], r["arm"], r["seed"]) for r in existing if r["crashed"] == "False"}


def attempt_counts(existing):
    c = defaultdict(int)
    for r in existing:
        c[(r["figure"], r["X"], r["arm"], r["seed"])] += 1
    return c


def load_existing():
    if not STATE_CSV.exists():
        return []
    with open(STATE_CSV) as f:
        return list(csv.DictReader(f))


def append_row(row):
    is_new = not STATE_CSV.exists()
    with open(STATE_CSV, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=KEYS, extrasaction="ignore")
        if is_new:
            w.writeheader()
        w.writerow(row)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=24)
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    existing = load_existing()
    done = already_done(existing)
    counts = attempt_counts(existing)

    pending = []
    for figure, X, arm, seed, extra in all_combos():
        key = (figure, str(X), arm, str(seed))
        if key in done:
            continue
        used = counts.get(key, 0)
        if used >= MAX_ATTEMPTS:
            continue  # permanently failed, already logged
        pending.append((figure, X, arm, seed, extra, used))

    print(f"{len(done)} combos already done; {len(pending)} pending "
          f"(of {len(all_combos())} total); {args.workers} workers")

    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {}
        remaining = list(pending)
        inflight = set()

        def submit_next():
            if not remaining:
                return
            figure, X, arm, seed, extra, used = remaining.pop()
            key = (figure, str(X), arm, str(seed))
            if key in inflight:
                remaining.insert(0, (figure, X, arm, seed, extra, used))
                return
            inflight.add(key)
            fut = pool.submit(run_attempt, figure, X, arm, seed, used + 1, extra)
            futures[fut] = (figure, X, arm, seed, extra, used, key)

        for _ in range(args.workers):
            submit_next()

        n_done = 0
        n_total = len(pending)
        print(f"submitted {len(futures)} initial jobs")
        while futures:
            # return_when=FIRST_COMPLETED returns as soon as *any* future finishes, without
            # waiting for the rest -- unlike list(as_completed(...)), which blocks until every
            # future currently in `futures` is done before yielding the first one. That bug is
            # why the first run of this script collapsed to ~1 concurrent worker instead of
            # `--workers`: each pass through the loop silently waited for the whole in-flight
            # batch before submitting a single replacement.
            done_futs, _ = wait(futures, return_when=FIRST_COMPLETED)
            for fut in done_futs:
                figure, X, arm, seed, extra, used, key = futures.pop(fut)
                inflight.discard(key)
                try:
                    row = fut.result()
                except Exception as e:
                    print(f"WORKER ERROR {key}: {e}", file=sys.stderr)
                    row = dict(figure=figure, X=X, arm=arm, seed=seed, attempt=used + 1,
                               crashed=True, wall_s=0)
                append_row(row)
                n_done += 1
                status = "OK" if row.get("crashed") in (False, "False") else "CRASH"
                sat = row.get("SAT", float("nan"))
                print(f"[{n_done}/{n_total}] {figure} X={X} {arm} seed={seed} attempt={used+1} "
                      f"{status} SAT={sat} wall={row.get('wall_s')}s inflight={len(futures)+1}")
                if status == "CRASH" and used + 1 < MAX_ATTEMPTS:
                    remaining.append((figure, X, arm, seed, extra, used + 1))
                    n_total += 1
                submit_next()

    print("Full grid complete.")


if __name__ == "__main__":
    main()
