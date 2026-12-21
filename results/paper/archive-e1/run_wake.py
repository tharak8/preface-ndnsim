"""B4: how much of the advantage survives when the belief update is misspecified?

Assumption 3 draws each producer's on/off state once per duty-cycle period and holds it, which
is what makes the belief update (2) an exact posterior. Section III-B states plainly that a
deterministic or slowly varying wake schedule -- TSCH, LoRaWAN class A/B, most low-power MACs
-- violates that, and evaluates only the Bernoulli case. This sweep evaluates the other two.

DutyCycleProducer's WakeSchedule holds long-run availability fixed at DutyCycle and changes
only its structure, so the arms remain comparable and the only thing that moves is whether
"off for this whole period" is a state the world has. Protocol is the paper's own: each arm is
bisected separately to a common realized energy at each schedule, so no arm can buy service by
spending more.

Horizon is 5000 slots rather than the paper's 20000: this is an internal comparison across
three schedules under one protocol, not a number to be read against the main sweeps.

    python3 run_wake.py --workers 8
"""
from __future__ import annotations

import argparse, csv
from concurrent.futures import ProcessPoolExecutor, as_completed

from harness import CEILING_LAM, BASE, OUT, SEEDS, flags_for, run_sim

SCHEDULES = ["bernoulli", "deterministic", "jittered"]
NSLOTS = 5000
from spec import NOMINAL_ENERGY
TARGET = NOMINAL_ENERGY  # probes/minislot: the matched-energy target the rest of the paper uses
RUNS_CSV = OUT / "wake" / "wake_runs.csv"   # where make_wake_numbers.py reads it
RUNS_CSV.parent.mkdir(parents=True, exist_ok=True)


def energy_of(arm, lam, sched, seed=1):
    f = flags_for(arm, lam, seed)
    f.update(nSlots=NSLOTS, wakeSchedule=sched)
    r = run_sim(f)
    return r.get("mean_energy_per_slot", float("nan"))


def calibrate(arm, sched, lo=0.05, hi=200.0, iters=13):
    """Bisect lambda to TARGET. Realized energy falls as lambda rises."""
    if TARGET >= 1.0:
        return CEILING_LAM   # see harness.CEILING_LAM
    for _ in range(iters):
        mid = (lo * hi) ** 0.5
        e = energy_of(arm, mid, sched)
        if e != e:
            hi = mid
            continue
        if e > TARGET:
            lo = mid
        else:
            hi = mid
    return (lo * hi) ** 0.5


def one(job):
    arm, sched, lam, seed = job
    f = flags_for(arm, lam, seed)
    f.update(nSlots=NSLOTS, wakeSchedule=sched)
    row = dict(arm=arm, schedule=sched, lam=lam, seed=seed)
    row.update(run_sim(f))
    print(f"[{sched} {arm} s{seed}] rc={row['rc']} SAT={row.get('SAT')} "
          f"E={row.get('mean_energy_per_slot')}", flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()

    lam = {}
    with ProcessPoolExecutor(max_workers=min(a.workers, 6)) as pool:
        futs = {pool.submit(calibrate, arm, s): (arm, s)
                for s in SCHEDULES for arm in ("proposed", "fresh")}
        for fu in as_completed(futs):
            arm, s = futs[fu]
            lam[(arm, s)] = fu.result()
            print(f"calibrated {arm} on {s}: lambda={lam[(arm, s)]:.4f}", flush=True)

    jobs = [(arm, s, lam[(arm, s)], seed)
            for s in SCHEDULES for arm in ("proposed", "fresh") for seed in SEEDS]
    keys = ["arm", "schedule", "lam", "seed", "rc", "wall_s", "issued", "served", "hits",
            "SAT", "HR", "J", "RToF", "energy_spent", "mean_energy_per_slot", "probes",
            "mean_delay_slots", "wake_schedule", "error"]
    rows = []
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for fu in as_completed([pool.submit(one, j) for j in jobs]):
            rows.append(fu.result())
    with open(RUNS_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    print(f"wrote {RUNS_CSV} ({len(rows)} runs)")


if __name__ == "__main__":
    main()
