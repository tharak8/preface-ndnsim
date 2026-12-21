"""Robustness to a correlated link: what survives when losses arrive in bursts?

Assumption 5 makes each probe an independent Bernoulli(n_i) trial, and that independence is
what makes the belief update (2) an exact posterior -- a failed probe is then evidence about
sleep and nothing else. Real low-power links fade. Under bursty loss a failure run can be
entirely link-driven, so the belief charges it to the duty cycle and abandons a producer that
is awake. This sweep evaluates that violation rather than only declaring it.

GilbertErrorModel (examples/ndn-preface-simulation.cpp) holds long-run delivery fixed at n_i and
changes only its clustering, so the arms remain comparable and the only thing that moves is
whether a failure run carries the evidence (2) assumes it does. zeta is the lag-1
autocorrelation of the success indicator; mean bad run is 1/((1-zeta) n_i) probes.

zeta = 0 takes the identical RateErrorModel code path as the rest of the paper, so that row is
a bit-for-bit reproduction of the main sweep and not merely a distributional match. It is the
regression test: if it moves, the harness is wrong, not the channel.

Protocol is the paper's own: each arm is bisected separately to a common realized energy at
each zeta, so no arm can buy service by spending more.

Horizon is 5000 slots rather than the paper's 20000, matching run_wake.py: this is an internal
comparison across three channels under one protocol, not a number to be read against the main
sweeps.

    python3 run_burst.py --workers 8
"""
from __future__ import annotations

import argparse, csv
from concurrent.futures import ProcessPoolExecutor, as_completed

from harness import OUT, SEEDS, flags_for, run_sim

# zeta = 0 is the i.i.d. control. At the nominal n_i these are mean bad runs of roughly 1.7,
# 3.3 and 8.3 probes -- the last is long enough to exhaust a whole episode's persistence.
ZETAS = [0.0, 0.5, 0.8]
NSLOTS = 5000
from spec import NOMINAL_ENERGY
TARGET = NOMINAL_ENERGY  # probes/minislot: the matched-energy target the rest of the paper uses
RUNS_CSV = OUT / "burst" / "burst_runs.csv"


def energy_of(arm, lam, zeta, seed=1):
    f = flags_for(arm, lam, seed)
    f.update(nSlots=NSLOTS, linkBurst=zeta)
    return run_sim(f).get("mean_energy_per_slot", float("nan"))


def calibrate(arm, zeta, lo=0.05, hi=200.0, iters=13):
    """Bisect lambda to TARGET. Realized energy falls as lambda rises."""
    for _ in range(iters):
        mid = (lo * hi) ** 0.5
        e = energy_of(arm, mid, zeta)
        if e != e:
            hi = mid
            continue
        if e > TARGET:
            lo = mid
        else:
            hi = mid
    return (lo * hi) ** 0.5


def one(job):
    arm, zeta, lam, seed = job
    f = flags_for(arm, lam, seed)
    f.update(nSlots=NSLOTS, linkBurst=zeta)
    row = dict(arm=arm, zeta=zeta, lam=lam, seed=seed)
    row.update(run_sim(f))
    print(f"[zeta={zeta} {arm:8} s{seed}] rc={row['rc']} SAT={row.get('SAT')} "
          f"E={row.get('mean_energy_per_slot')}", flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()

    lam = {}
    with ProcessPoolExecutor(max_workers=min(a.workers, 6)) as pool:
        futs = {pool.submit(calibrate, arm, z): (arm, z)
                for z in ZETAS for arm in ("proposed", "fresh")}
        for fu in as_completed(futs):
            arm, z = futs[fu]
            lam[(arm, z)] = fu.result()
            print(f"calibrated {arm} at zeta={z}: lambda={lam[(arm, z)]:.4f}", flush=True)

    jobs = [(arm, z, lam[(arm, z)], seed)
            for z in ZETAS for arm in ("proposed", "fresh") for seed in SEEDS]
    keys = ["arm", "zeta", "lam", "seed", "rc", "wall_s", "issued", "served", "hits",
            "SAT", "HR", "J", "RToF", "energy_spent", "mean_energy_per_slot", "probes",
            "probe_successes", "mean_delay_slots", "error"]
    rows = []
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for fu in as_completed([pool.submit(one, j) for j in jobs]):
            rows.append(fu.result())
    RUNS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(RUNS_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    print(f"wrote {RUNS_CSV} ({len(rows)} runs)")


if __name__ == "__main__":
    main()
