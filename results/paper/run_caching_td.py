"""Case 2 with T_L = T_D, the period T_D swept (exploratory; replaces the T_L = 10 T_D design).

With T_L = T_D the forwarder's price (T_D - t) is exactly what a fetched copy is worth, so the
threshold and the retention rule agree. Longer periods give a cached copy more reuse, which is
where retention can pay. Protocol as run_caching.py: forwarding fixed (oracle PreFACE), only the
CS rule changes, all rules matched to the energy LU spends at a reference lambda. Gains scale with
T_D (the price is d b l (T_D - t)), so the reference lambda and the bisection range scale with
T_D/20; horizons scale so every run spans at least 50 periods.

    PREFACE_BIN=bin/sim-v12 python3 run_caching_td.py --workers 50
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
from concurrent.futures import ProcessPoolExecutor, as_completed

from harness import OUT, run_sim

RULES = ["lru", "lfu", "cfpc", "pfc", "lu", "calu"]
TDS = [20, 100, 200, 500, 1000, 2000]
CHANNELS = {"op": dict(linkLow=0.5, linkHigh=0.95), "wide": dict(linkLow=0.01, linkHigh=0.8)}
SEEDS = list(range(1, 11))
WORLD = 1
BASE = dict(nProducers=100, nConsumers=50, gamma=0.02, zipfS=0.8, slotMs=10, rdSlots=0,
            cacheSize=6, probeBudget=1, radioCap=1, dutyLow=0.5, dutyHigh=0.5, linkBimodal="true")

RUNS_CSV = OUT / "caching_td_runs.csv"
LAM_JSON = OUT / "caching_td_lambda.json"
KEYS = ["channel", "TD", "rule", "seed", "lam", "rc", "wall_s", "issued", "served", "hits",
        "SAT", "HR", "J", "RToF", "energy_spent", "mean_delay_slots", "probes",
        "mean_energy_per_slot", "error"]


def scale(td):
    return td / 20.0


def horizon(td):
    return max(20000, 50 * td)


def cal_horizon(td):
    return max(4000, 10 * td)


def flags(ch, td, rule, lam, seed, slots):
    f = dict(BASE)
    f.update(CHANNELS[ch])
    f.update({"tdSlots": td, "nSlots": slots, "cachePolicy": rule, "lambda": lam,
              "worldSeed": WORLD, "trafficSeed": seed, "rngRun": seed, "demandWeighted": "true"})
    return f


def target_run(job):
    ch, td, seed = job
    r = run_sim(flags(ch, td, "lu", 0.005 * scale(td), seed, cal_horizon(td)))
    return (ch, td), r.get("mean_energy_per_slot", float("nan"))


def calibrate(job):
    ch, td, rule, target = job
    lo, hi = 0.0, 2.0 * scale(td)
    for _ in range(16):
        mid = (lo + hi) / 2
        e = run_sim(flags(ch, td, rule, mid, 1, cal_horizon(td))).get("mean_energy_per_slot",
                                                                      float("nan"))
        if e != e:
            raise RuntimeError(f"{ch}/{td}/{rule}: calibration run failed")
        lo, hi = (mid, hi) if e > target else (lo, mid)
    lam = (lo + hi) / 2
    print(f"{ch} TD={td} {rule}: target={target:.4f} -> lambda={lam:.5f}", flush=True)
    return f"{ch}:{td}:{rule}", lam


def run_one(job):
    ch, td, rule, seed, lam = job
    row = dict(channel=ch, TD=td, rule=rule, seed=seed, lam=round(lam, 6))
    row.update(run_sim(flags(ch, td, rule, lam, seed, horizon(td))))
    print(f"[{ch} TD={td} {rule} s{seed}] rc={row['rc']} SAT={row.get('SAT')} "
          f"HR={row.get('HR')}", flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=50)
    ap.add_argument("--tds", nargs="+", type=int, default=TDS)
    ap.add_argument("--channels", nargs="+", default=list(CHANNELS))
    a = ap.parse_args()

    state = json.loads(LAM_JSON.read_text()) if LAM_JSON.exists() else {}
    targets, lams = state.get("targets", {}), state.get("lambdas", {})

    def save():
        LAM_JSON.write_text(json.dumps({"targets": targets, "lambdas": lams}, indent=2,
                                       sort_keys=True))

    pts = [(ch, td) for ch in a.channels for td in a.tds]
    need = [(ch, td, s) for ch, td in pts for s in SEEDS if f"{ch}:{td}" not in targets]
    if need:
        print(f"measuring {len(need)} target-energy runs", flush=True)
        acc = {}
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            for key, e in pool.map(target_run, need):
                acc.setdefault(key, []).append(e)
        for (ch, td), es in acc.items():
            targets[f"{ch}:{td}"] = st.mean(v for v in es if v == v)
        save()

    cal = [(ch, td, r, targets[f"{ch}:{td}"]) for ch, td in pts for r in RULES
           if f"{ch}:{td}:{r}" not in lams]
    if cal:
        print(f"calibrating {len(cal)} lambdas", flush=True)
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            for k, v in pool.map(calibrate, cal):
                lams[k] = v
                save()

    done = set()
    if RUNS_CSV.exists():
        with open(RUNS_CSV) as f:
            done = {(r["channel"], r["TD"], r["rule"], r["seed"])
                    for r in csv.DictReader(f) if r["rc"] == "0"}
    # longest periods first so the slowest runs start early
    jobs = [(ch, td, r, s, lams[f"{ch}:{td}:{r}"]) for ch, td in sorted(pts, key=lambda p: -p[1])
            for r in RULES for s in SEEDS if (ch, str(td), r, str(s)) not in done]
    print(f"{len(jobs)} runs to do ({len(done)} already complete)", flush=True)
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futs = [pool.submit(run_one, j) for j in jobs]
        for i, fu in enumerate(as_completed(futs), 1):
            row = fu.result()
            new = not RUNS_CSV.exists()
            with open(RUNS_CSV, "a", newline="") as f:
                w = csv.DictWriter(f, fieldnames=KEYS, extrasaction="ignore")
                if new:
                    w.writeheader()
                w.writerow(row)
            if i % 50 == 0:
                print(f"--- {i}/{len(jobs)}", flush=True)
    print(f"wrote {RUNS_CSV}")


if __name__ == "__main__":
    main()
