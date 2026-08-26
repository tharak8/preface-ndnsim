#!/usr/bin/env python3
"""Drives ns3.35-ndn-maclarn-simulation-debug across the 4 sweeps matched to
pacer_short.tex's fig:cache, fig:energy, fig:producers, fig:mcrank (oracle "proposed"
vs "fresh" only -- LA/learned/LFU/CFPC aren't ported to C++, see README).

Reduced scale vs the paper (nSlots=2000 not 20000, 2 seeds not 10 -- see docs/VALIDATION.md)
so this runs in minutes, not hours, and to reduce exposure to the pre-existing NFD
NameTree/PIT assertion bug (results/README.md) that intermittently truncates a run at this
scale; crashed runs are recorded, not silently dropped or averaged in.
"""
import csv
import json
import subprocess
import sys
from pathlib import Path

BIN = Path("/Users/tharak/ndnSIM/ns-3/build/src/ndnSIM/examples/ns3.35-ndn-maclarn-simulation-debug")
OUT = Path("/Users/tharak/ndnSIM/results/matched_check")
RAW = OUT / "raw2"
RAW.mkdir(parents=True, exist_ok=True)

LAM_PROPOSED = 1.5930
LAM_FRESH = 12.2131
SEEDS = [1, 2]
BASE = dict(nProducers=50, nConsumers=200, gamma=0.05, zipfS=0.8,
            slotMs=10, tdSlots=40, nSlots=2000, cacheSize=10, probeBudget=5)


def run_one(tag, seed, arm, extra):
    d = RAW / tag
    d.mkdir(parents=True, exist_ok=True)
    args = dict(BASE)
    args.update(extra)
    lam = LAM_PROPOSED if arm == "proposed" else LAM_FRESH
    dw = "true" if arm == "proposed" else "false"
    cmd = [str(BIN)]
    for k, v in args.items():
        cmd.append(f"--{k}={v}")
    cmd += [f"--lambda={lam}", f"--demandWeighted={dw}", f"--rngRun={seed}"]
    log = d / "run.log"
    with open(log, "w") as f:
        rc = subprocess.run(cmd, cwd=d, stdout=f, stderr=subprocess.STDOUT).returncode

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

    issued = sumfield("rate-trace.txt", "InInterests", args["nProducers"] + 1, 7)  # PacketRaw col idx 7 (0-based)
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
    txt = log.read_text() if log.exists() else ""
    for line in txt.splitlines():
        if line.startswith("PROBE_TOTALS"):
            parts = dict(p.split("=") for p in line.split()[1:])
            probes, successes = int(parts["probes"]), int(parts["successes"])
    sat = delivered / issued if issued else float("nan")
    hits = delivered - successes
    hr = hits / issued if issued else float("nan")
    mean_delay = sum(delays) / len(delays) if delays else float("nan")
    return dict(tag=tag, seed=seed, arm=arm, lam=lam, issued=issued, delivered=delivered,
                SAT=sat, HR=hr, mean_delay_s=mean_delay, probes=probes,
                probe_successes=successes, crashed=(rc != 0), **extra)


def sweep(name, param, values, rows_out, extra_fixed=None, probe_dump=False):
    for val in values:
        for arm in ("proposed", "fresh"):
            for seed in SEEDS:
                tag = f"{name}_{param}{val}_{arm}_s{seed}"
                extra = {param: val}
                if extra_fixed:
                    extra.update(extra_fixed)
                if probe_dump and seed == SEEDS[0]:
                    extra["probeCountFile"] = str((RAW / tag / "probe-counts.txt").resolve())
                    (RAW / tag).mkdir(parents=True, exist_ok=True)
                row = run_one(tag, seed, arm, extra)
                row["figure"] = name
                row["X"] = val
                rows_out.append(row)
                print(name, row["X"], arm, seed, "SAT=%.4f HR=%.4f crashed=%s" %
                      (row["SAT"], row["HR"], row["crashed"]))


def main():
    rows = []
    sweep("cache", "cacheSize", [1, 2, 5, 10, 15, 20, 30, 50], rows)
    sweep("energy", "probeBudget", [1, 2, 3, 5, 7, 10], rows, extra_fixed=dict(cacheSize=10))
    sweep("producers", "nProducers", [10, 20, 30, 50], rows, extra_fixed=dict(cacheSize=10))
    # mcrank: one run per arm at the baseline point, with the per-producer dump enabled
    sweep("mcrank", "cacheSize", [10], rows, probe_dump=True)

    with open(OUT / "all_sweeps.json", "w") as f:
        json.dump(rows, f, indent=2)
    keys = ["figure", "X", "arm", "seed", "lam", "issued", "delivered", "SAT", "HR",
            "mean_delay_s", "probes", "probe_successes", "crashed"]
    with open(OUT / "all_sweeps.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"\nWrote {len(rows)} rows to {OUT/'all_sweeps.csv'}")


if __name__ == "__main__":
    sys.exit(main())
