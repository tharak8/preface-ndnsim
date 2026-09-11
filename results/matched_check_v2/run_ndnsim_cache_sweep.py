#!/usr/bin/env python3
"""Re-run the ndnSIM side of the reduced-scale cache sweep against the fixed build, at the
exact points results/matched_check/python_side_full.json already covers (T_SLOTS=2000,
2 seeds, forwarding_suite() defaults, the paper's calibrated lambdas).

Metrics come from the scenario's own SUMMARY line now, which uses engine.py's definitions
(issued = CS hits + misses; served = hits + requests aggregated behind fetched episodes) --
not from L3RateTracer/AppDelayTracer, which measure different things. See the scenario header.
"""
import csv, json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BIN = "/Users/tharak/ndnSIM/ns-3/build/src/ndnSIM/examples/ns3.35-ndn-preface-simulation-debug"
OUT = Path(__file__).parent
T_SLOTS = 2000
SEEDS = [1, 2]
LAM_PROPOSED = 1.5930
LAM_FRESH = 12.2131
BASE = dict(nProducers=50, nConsumers=200, gamma=0.05, zipfS=0.8,
            slotMs=10, tdSlots=40, nSlots=T_SLOTS, probeBudget=5)


def run(figure, X, arm, seed, extra, probe_file=None):
    args = dict(BASE); args.update(extra)
    lam = LAM_PROPOSED if arm == "proposed" else LAM_FRESH
    cmd = [BIN] + [f"--{k}={v}" for k, v in args.items()]
    cmd += [f"--lambda={lam}",
            f"--demandWeighted={'true' if arm == 'proposed' else 'false'}",
            f"--rngRun={seed}"]
    if probe_file:
        cmd.append(f"--probeCountFile={probe_file}")
    p = subprocess.run(cmd, capture_output=True, text=True)
    row = dict(figure=figure, X=X, arm=arm, seed=seed, lam=lam, rc=p.returncode)
    m = re.search(r"^SUMMARY (.*)$", p.stdout, re.M)
    if m:
        for kv in m.group(1).split():
            k, v = kv.split("=")
            row[k] = float(v) if "." in v or "nan" in v else int(v)
    else:
        row["error"] = (p.stderr or p.stdout)[-2000:]
    print(f"[{figure} X={X} {arm} s{seed}] rc={p.returncode} "
          f"SAT={row.get('SAT')} HR={row.get('HR')} probes={row.get('probes')}", flush=True)
    return row


jobs = []
for ch in [1, 2, 5, 10, 15, 20, 30, 50]:
    for arm in ("proposed", "fresh"):
        for s in SEEDS:
            jobs.append(("cache", ch, arm, s, {"cacheSize": ch}, None))
# fig:mcrank -- per-producer probe counts at the base point, one seed per arm
for arm in ("proposed", "fresh"):
    jobs.append(("mcrank", 10, arm, 1, {"cacheSize": 10},
                 str(OUT / f"mcrank_{arm}.txt")))

with ThreadPoolExecutor(max_workers=8) as pool:
    rows = list(pool.map(lambda j: run(*j), jobs))

keys = sorted({k for r in rows for k in r})
with open(OUT / "ndnsim_v2.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
print(f"\nwrote {len(rows)} rows; crashes: {sum(1 for r in rows if r['rc'] != 0)}")
