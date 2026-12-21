"""tab:worlds -- paired PreFACE-FRESH differences over independent producer populations.

Port of experiments/run_r1_multiworld.py's protocol, which exists to answer a specific
objection: every error bar in the sweeps is taken over traffic seeds with ONE population held
fixed, so it measures simulation noise, not the sampling error of the population the claim
generalises over. That is why sigma-counts of 100+ sit next to differences of a few points.
Here the unit of replication is the population.

Protocol, matching the reference:
  * 20 independent populations; within each, the two arms see the *same* population, so the
    PreFACE-FRESH difference is paired and the population draw cancels.
  * lambda is calibrated per world AND per configuration, each arm to a common realised energy:
    NOMINAL_ENERGY (0.4 probes per minislot), or BUDGET_LEVELS["tight"] for the tight-budget
    configuration. This matches the sweeps, which are energy-matched per point since the
    publication-clock campaign (2026-10-28). Holding each world's nominal lambda across its
    configurations, as the reference protocol did, compares the arms at a fixed price, and the
    realised energies then drift apart along the axis (at C*gamma=4, FRESH spent 2.2x
    PreFACE's energy), so the table measured spending rather than allocation.
  * 3 traffic seeds per (world, config, arm), averaged, before the between-world statistics.

    python3 run_worlds.py --workers 50
"""
from __future__ import annotations

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor, as_completed

from harness import CEILING_LAM, OUT, flags_for, run_sim

WORLDS = list(range(1, 21))
SEEDS = [1]   # 2026-11-23 E*=1 campaign: one traffic seed per population (was 3)
from spec import BUDGET_LEVELS, NOMINAL_ENERGY
TARGET_ENERGY = NOMINAL_ENERGY
CAL_SLOTS = 4000

# The short paper's table: the nominal point plus the bracketing points of every crossing.
# Labels are the reference's; the paper prints them as C*gamma and |Prod|.
CONFIGS = [
    ("nominal",    {}),
    ("gamma0.02",  dict(gamma=0.02)),          # C*gamma = 4
    ("gamma0.03",  dict(gamma=0.03)),          # C*gamma = 6
    ("cacheK1",    dict(cacheSize=1)),
    ("cacheK2",    dict(cacheSize=2)),
    ("N80",        dict(nProducers=80)),
    ("N90",        dict(nProducers=90)),
    ("N100",       dict(nProducers=100)),
    ("N100_ratio", dict(nProducers=100, cacheSize=20)),   # C_H held at 0.2N
    # The tightest budget is the paper's most-quoted point, so it gets the population
    # denominator too rather than only the single-population figure. Under one transmission
    # per minislot the budget is an energy target, not a probe cap (see CONFIG_TARGET).
    ("tight",      {}),
    # The abstract's headline is the population figure under the paper's own retention rule,
    # not under the LRU the sweeps substitute, so the nominal point is repeated under LU.
    ("nominal_lu", dict(cachePolicy="lu")),
]
# every configuration other than the nominal point gets its own per-world calibration; the
# LU repeat of the nominal point differs only in retention and shares the nominal lambda
CONFIG_TARGET = {label: TARGET_ENERGY for label, _ in CONFIGS
                 if label not in ("nominal", "nominal_lu")}
CONFIG_TARGET["tight"] = BUDGET_LEVELS["tight"]
ARMS = ("proposed", "fresh")
RUNS_CSV = OUT / "worlds_runs.csv"
LAM_JSON = OUT / "worlds_lambda.json"
KEYS = ["world", "config", "arm", "seed", "lam", "rc", "wall_s", "issued", "served", "hits",
        "SAT", "HR", "J", "RToF", "energy_spent", "mean_delay_slots", "probes",
        "probe_successes", "mean_energy_per_slot", "episodes_started", "episodes_fetched",
        "episodes_gave_up", "episodes_expired", "error"]


def lam_key(world, arm, label):
    return f"{world}:{arm}:{label}" if label in CONFIG_TARGET else f"{world}:{arm}"


def calibrate(job):
    world, arm, label = job
    target = CONFIG_TARGET.get(label, TARGET_ENERGY)
    if target >= 1.0:
        return lam_key(world, arm, label), CEILING_LAM   # see harness.CEILING_LAM
    lo, hi = 0.0, 200.0
    for _ in range(14):
        mid = (lo + hi) / 2
        f = flags_for(arm, mid, 1, world=world, **dict(CONFIGS)[label])
        f["nSlots"] = CAL_SLOTS
        e = run_sim(f).get("mean_energy_per_slot", float("nan"))
        if e != e:
            raise RuntimeError(f"world {world} {arm}: calibration run failed")
        lo, hi = (mid, hi) if e > target else (lo, mid)
    lam = (lo + hi) / 2
    print(f"world {world} {arm} {label}: target={target} lambda={lam:.4f}", flush=True)
    return lam_key(world, arm, label), lam


def run_one(job):
    world, label, over, arm, seed, lam = job
    row = dict(world=world, config=label, arm=arm, seed=seed, lam=round(lam, 6))
    row.update(run_sim(flags_for(arm, lam, seed, world=world, **over)))
    print(f"[w{world} {label} {arm} s{seed}] rc={row['rc']} SAT={row.get('SAT')}", flush=True)
    return row


def done_keys():
    if not RUNS_CSV.exists():
        return set()
    with open(RUNS_CSV) as f:
        return {(r["world"], r["config"], r["arm"], r["seed"])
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
    cal_jobs = [(w, arm, label) for w in WORLDS for arm in ARMS
                for label in ["nominal"] + list(CONFIG_TARGET)
                if lam_key(w, arm, label) not in lam]
    print(f"calibrating {len(cal_jobs)} lambdas ({len(lam)} known)")
    if cal_jobs:
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            for k, v in pool.map(calibrate, cal_jobs):
                lam[k] = v
                LAM_JSON.write_text(json.dumps(lam, indent=2, sort_keys=True))

    done = done_keys()
    jobs = [(w, label, over, arm, s, lam[lam_key(w, arm, label)])
            for w in WORLDS for label, over in CONFIGS for arm in ARMS for s in SEEDS
            if (str(w), label, arm, str(s)) not in done]
    print(f"{len(jobs)} runs to do ({len(done)} already complete)")
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futs = [pool.submit(run_one, j) for j in jobs]
        for i, f in enumerate(as_completed(futs), 1):
            append(f.result())
            if i % 50 == 0:
                print(f"--- {i}/{len(jobs)}", flush=True)
    print(f"wrote {RUNS_CSV}")


if __name__ == "__main__":
    main()
