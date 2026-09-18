#!/usr/bin/env python3
"""Verification re-run: the same reduced-scale cache sweep as run_ndnsim_cache_sweep.py,
but at 10 seeds instead of 2, so the +0.05 SAT gap against Python can be tested against
the world-draw noise rather than assumed to sit above it."""
import csv, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BIN = "/Users/tharak/ndnSIM/ns-3/build/src/ndnSIM/examples/ns3.35-ndn-preface-simulation-debug"
OUT = Path(__file__).parent
SEEDS = list(range(1, 11))
LAM = {"proposed": 1.5930, "fresh": 12.2131}
BASE = dict(nProducers=50, nConsumers=200, gamma=0.05, zipfS=0.8,
            slotMs=10, tdSlots=40, nSlots=2000, probeBudget=5)

def run(job):
    X, arm, seed = job
    cmd = [BIN] + [f"--{k}={v}" for k, v in dict(BASE, cacheSize=X).items()]
    cmd += [f"--lambda={LAM[arm]}",
            f"--demandWeighted={'true' if arm == 'proposed' else 'false'}",
            f"--rngRun={seed}"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    row = dict(figure="cache", X=X, arm=arm, seed=seed, lam=LAM[arm], rc=p.returncode)
    m = re.search(r"^SUMMARY (.*)$", p.stdout, re.M)
    if m:
        for kv in m.group(1).split():
            k, v = kv.split("=")
            row[k] = float(v) if "." in v or "nan" in v else int(v)
    else:
        row["error"] = (p.stderr or p.stdout)[-500:]
    print(f"[C_H={X} {arm} s{seed}] rc={p.returncode} SAT={row.get('SAT')}", flush=True)
    return row

jobs = [(ch, arm, s) for ch in [1, 2, 5, 10, 15, 20, 30, 50]
        for arm in ("proposed", "fresh") for s in SEEDS]
with ThreadPoolExecutor(max_workers=24) as pool:
    rows = list(pool.map(run, jobs))

keys = sorted({k for r in rows for k in r})
with open(OUT / "ndnsim_10seed.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
    w.writeheader(); w.writerows(rows)
print(f"wrote {len(rows)} rows; nonzero rc: {sum(1 for r in rows if r['rc'] != 0)}")
