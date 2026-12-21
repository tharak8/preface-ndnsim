"""B3: does the ordering survive a shared, contended medium?

examples/ndn-preface-contention.cpp puts the router and every producer on one IEEE 802.15.4
PAN, so CSMA-CA contention, backoff and collisions are real physics rather than assumed away
(Remark 2 concedes they sit outside the analytical model). Consumers stay on point-to-point
links behind the router: contention belongs on the producer side, which is where the paper
argues it matters.

Rather than bisect each arm to one energy, this sweeps lambda over a grid and reports the whole
energy-service frontier, as Fig. 7 does for BestRoute on the point-to-point substrate. Reading
the frontier vertically answers the question at every budget instead of at one, and it avoids a
serial bisection whose every step costs a full run. BestRoute prices no energy and lands wherever
its retransmission policy puts it.

    python3 run_contention.py --workers 12
"""
from __future__ import annotations

import argparse, csv, os, re, subprocess, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = Path(os.environ.get("PREFACE_OUT", REPO / "results" / "paper")) / "contention"
OUT.mkdir(parents=True, exist_ok=True)
BIN = Path(os.environ.get("PREFACE_CONTENTION_BIN",
      REPO / "ns-3/build/src/ndnSIM/examples/ns3.35-ndn-preface-contention-optimized"))

# The scenario's own configuration. The slot is 40 ms rather than the point-to-point suite's
# 10 ms because the 250 kbit/s channel cannot carry probeBudget probes every 10 ms; T_D stays
# at 0.4 s, so T_D = 10 slots and the threshold has room to decay (Prop. V.1).
BASE = dict(nProducers=20, nConsumers=75, gamma=0.1, zipfS=0.8, slotMs=40, period=0.4,
            cacheSize=10, probeBudget=1, radioCap=1, simSeconds=200)
SEEDS = [1, 2, 3, 4, 5]
LAMBDAS = [0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0]

RUNS_CSV = OUT / "contention_runs.csv"
KEYS = ["arm", "lam", "seed", "rc", "wall_s", "issued", "served", "hits", "SAT", "HR", "J",
        "RToF", "probes", "probe_successes", "probes_out", "mean_delay_slots",
        "p50_delay_slots", "p95_delay_slots", "p99_delay_slots", "error"]
_SUMMARY = re.compile(r"^SUMMARY (.*)$", re.M)


def run_one(job):
    arm, lam, seed = job
    f = dict(BASE); f.update(strategy=arm, RngRun=seed)
    if arm != "best-route":
        f["lambda"] = lam
    cmd = [str(BIN)] + [f"--{k}={v}" for k, v in f.items()]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True)
    row = dict(arm=arm, lam=lam, seed=seed, rc=p.returncode,
               wall_s=round(time.time() - t0, 1))
    m = _SUMMARY.search(p.stdout)
    if m:
        for kv in m.group(1).split():
            k, v = kv.split("=", 1)
            try:
                row[k] = float(v) if ("." in v or "nan" in v or "e" in v) else int(v)
            except ValueError:
                row[k] = v
    else:
        row["error"] = (p.stderr or p.stdout)[-300:].replace("\n", " | ")
    print(f"[{arm} lam={lam} s{seed}] rc={row['rc']} SAT={row.get('SAT')} "
          f"E={row.get('probes_out')} t={row['wall_s']}s", flush=True)
    return row


def jobs_all():
    out = [("best-route", 0, s) for s in SEEDS]
    for lam in LAMBDAS:
        out += [(arm, lam, s) for arm in ("preface", "fresh") for s in SEEDS]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()

    done = set()
    if RUNS_CSV.exists():
        with open(RUNS_CSV) as f:
            done = {(r["arm"], r["lam"], r["seed"]) for r in csv.DictReader(f) if r["rc"] == "0"}
    jobs = [j for j in jobs_all() if (j[0], str(j[1]), str(j[2])) not in done]
    print(f"{len(jobs)} runs to do ({len(done)} already complete)", flush=True)

    new = not RUNS_CSV.exists()
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for fu in as_completed([pool.submit(run_one, j) for j in jobs]):
            with open(RUNS_CSV, "a", newline="") as f:
                w = csv.DictWriter(f, fieldnames=KEYS, extrasaction="ignore")
                if new:
                    w.writeheader(); new = False
                w.writerow(fu.result())
    print(f"wrote {RUNS_CSV}")


if __name__ == "__main__":
    main()
