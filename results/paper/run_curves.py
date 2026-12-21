"""fig:curves -- service delivered at a given energy budget, PreFACE against stock NFD.

Each scheme trades energy for service through one knob, so comparing them at a single setting
each would let that choice decide the answer. PreFACE's knob is the price lambda. BestRoute's is
its retransmission-suppression interval: with requests for one content aggregating into a
single PIT entry, that interval decides how often a still-unsatisfied entry is forwarded again,
which is exactly its energy dial.

Two things about the baselines are worth knowing before reading the figure:

* **BestRoute, Multicast and ASF coincide here.** Each content has exactly one producer, so
  there is one next hop per name and the three differ only in how they choose among next hops.
  Verified: identical SAT and identical forwarded-Interest counts. They are run anyway, as
  evidence rather than assumption, but they contribute one operating point, not three.
* **NFD hardcodes the suppression interval** (10ms initial, 250ms max) and its strategy rejects
  parameters. Sweeping it needs the small parameter hook added to BestRouteStrategy; an
  instance named without parameters is unchanged, so the "as deployed" point is stock NFD.

    python3 run_curves.py --workers 50
"""
from __future__ import annotations

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor, as_completed

from harness import BASE, LAM_FIXED, OUT, SEEDS, WORLD_SEED, flags_for, run_sim

# PreFACE's frontier: lambda from "price nothing" to "price almost everything out"
# (at one transmission per minislot: from the radio's ceiling down to about a tenth of it;
# 3.3142 is the nominal calibration)
LAMBDAS = [0.05, 1.0, 1.75, 2.25, 2.75, 3.3142, 4.0, 5.0, 6.5, 8.0, 11.0, 16.0]
# BestRoute's frontier: the suppression interval, in ms
RETX_MS = [10]   # one-shot (2026-11-26): no re-forwarding, so the suppression interval is inert

RUNS_CSV = OUT / "curves_runs.csv"
KEYS = ["arm", "X", "seed", "rc", "wall_s", "issued", "served", "hits", "SAT", "HR", "J",
        "RToF", "SATd", "served_in_time",
        "energy_spent", "mean_energy_per_slot", "probes", "probes_out",
        "mean_delay_slots", "p50_delay_slots", "p95_delay_slots", "p99_delay_slots",
        "pit_detached_erases", "error"]


def jobs_all():
    out = []
    for lam in LAMBDAS:
        out += [("preface", lam, s) for s in SEEDS]
    for ms in RETX_MS:
        out += [("best-route", ms, s) for s in SEEDS]
    # the deployed operating points
    out += [("multicast", 0, s) for s in SEEDS]
    out += [("asf", 0, s) for s in SEEDS]
    out += [("la", 0, s) for s in SEEDS]
    return out


def run_one(job):
    arm, x, seed = job
    if arm == "preface":
        f = flags_for("proposed", x, seed)
    elif arm == "la":
        f = flags_for("la", LAM_FIXED["la"], seed)
    else:
        f = dict(BASE)
        f.update({"lambda": LAM_FIXED["proposed"], "worldSeed": WORLD_SEED,
                  "trafficSeed": seed, "rngRun": seed, "strategy": arm})
        if arm == "best-route":
            f["retxInitialMs"] = x
        f["oneShot"] = "true"
    row = dict(arm=arm, X=x, seed=seed)
    row.update(run_sim(f))
    print(f"[{arm} X={x} s{seed}] rc={row['rc']} SAT={row.get('SAT')} "
          f"E={row.get('mean_energy_per_slot')}", flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=50)
    a = ap.parse_args()

    done = set()
    if RUNS_CSV.exists():
        with open(RUNS_CSV) as f:
            done = {(r["arm"], r["X"], r["seed"]) for r in csv.DictReader(f) if r["rc"] == "0"}
    jobs = [j for j in jobs_all() if (j[0], str(j[1]), str(j[2])) not in done]
    print(f"{len(jobs)} runs to do ({len(done)} already complete)")

    new = not RUNS_CSV.exists()
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futs = [pool.submit(run_one, j) for j in jobs]
        for fu in as_completed(futs):
            with open(RUNS_CSV, "a", newline="") as f:
                w = csv.DictWriter(f, fieldnames=KEYS, extrasaction="ignore")
                if new:
                    w.writeheader()
                    new = False
                w.writerow(fu.result())
    print(f"wrote {RUNS_CSV}")


if __name__ == "__main__":
    main()
