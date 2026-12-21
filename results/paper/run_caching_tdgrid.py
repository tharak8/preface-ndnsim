"""Case 2 at T_L = T_D: find where retention pays most, then confirm there.

Grids (pick with --grid):
  explore  T_D=500, both channels, C in {2,4,6,10,16} x z in {0.4,0.8,1.2}, 5 seeds
  confirm  the chosen (channel, C, z) given on the command line, T_D swept 20..6000, 20 seeds
  calu     wide channel, C in {3,4,5} x z in {0.6,0.8} x T_D in {500,1000,2000}, 20 seeds:
           the neighbourhood of the one explore cell where CALU led LU on SAT, HR and J
  fig      fig:retention's four rows (T_D, C, link ceiling, z) through wide/T_D=2000/C=3/z=0.8,
           20 seeds; points already in the calu grid's runs are copied from it, not rerun

Protocol as run_caching_td.py (forwarding fixed: oracle PreFACE; only the CS rule changes; every
rule matched to the energy LU spends at a reference lambda scaled by T_D/20), with tighter
matching: calibration runs span at least 20 periods, and the target averages 5 seeds.

    PREFACE_BIN=... python3 run_caching_tdgrid.py --grid explore --workers 50
    PREFACE_BIN=... python3 run_caching_tdgrid.py --grid confirm --channel wide --C 6 --z 0.8
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed

from harness import OUT, run_sim

RULES = ["lru", "lfu", "cfpc", "pfc", "lu", "calu"]
CHANNELS = {"op": dict(linkLow=0.5, linkHigh=0.95), "wide": dict(linkLow=0.01, linkHigh=0.8)}
# the link-quality row of fig:retention: the wide channel's floor, its ceiling swept
LINK_HIGHS = [0.2, 0.35, 0.5, 0.65]
CHANNELS.update({f"w{h}": dict(linkLow=0.01, linkHigh=h) for h in LINK_HIGHS})
# fig:retention: around the calu grid's strongest cell (wide, T_D=2000, C=3, z=0.8), one axis
# at a time; tagged with the row each point belongs to (the centre is in all four)
FIG_CENTRE = ("wide", 2000, 3, 0.8)
FIG_ROWS = {
    "td": [("wide", td, 3, 0.8) for td in [20, 100, 200, 500, 1000, 2000, 6000]],
    "cap": [("wide", 2000, C, 0.8) for C in [1, 2, 3, 4, 5, 6, 8, 10]],
    "link": [(f"w{h}", 2000, 3, 0.8) for h in LINK_HIGHS] + [FIG_CENTRE],
    "skew": [("wide", 2000, 3, z) for z in [0.0, 0.1, 0.2, 0.3, 0.4, 0.6, 0.8, 1.0]],
}
WORLD = 1
BASE = dict(nProducers=100, nConsumers=50, gamma=0.02, slotMs=10, rdSlots=0, probeBudget=1,
            radioCap=1, dutyLow=0.5, dutyHigh=0.5, linkBimodal="true")
KEYS = ["grid", "channel", "TD", "C", "z", "rule", "seed", "lam", "rc", "wall_s", "issued",
        "served", "hits", "SAT", "HR", "J", "RToF", "energy_spent", "mean_delay_slots", "probes",
        "mean_energy_per_slot", "error"]


def horizon(td, periods):
    return max(20000, periods * td)


def cal_horizon(td):
    return max(8000, 20 * td)


def flags(pt, rule, lam, seed, slots):
    ch, td, C, z = pt
    f = dict(BASE)
    f.update(CHANNELS[ch])
    f.update({"tdSlots": td, "cacheSize": C, "zipfS": z, "nSlots": slots, "cachePolicy": rule,
              "lambda": lam, "worldSeed": WORLD, "trafficSeed": seed, "rngRun": seed,
              "demandWeighted": "true"})
    return f


def key(pt):
    return ":".join(str(v) for v in pt)


def target_run(job):
    pt, seed = job
    r = run_sim(flags(pt, "lu", 0.005 * pt[1] / 20.0, seed, cal_horizon(pt[1])))
    return pt, r.get("mean_energy_per_slot", float("nan"))


def cal_eval(job):
    pt, rule, lam = job
    e = run_sim(flags(pt, rule, lam, 1, cal_horizon(pt[1]))).get("mean_energy_per_slot",
                                                                 float("nan"))
    if e != e:
        raise RuntimeError(f"{key(pt)}/{rule}: calibration run failed")
    return (pt, rule, lam), e


def calibrate_all(cal, pool, rounds=4, k=8):
    """Each round evaluates k prices per (point, rule) in parallel and keeps the bracket where the
    energy crosses the target (energy falls in lambda); the answer interpolates inside it."""
    br = {(pt, r): [0.0, 2.0 * pt[1] / 20.0, tgt] for pt, r, tgt in cal}
    for rnd in range(rounds):
        jobs = []
        for (pt, r), (lo, hi, _) in br.items():
            jobs += [(pt, r, lo + (hi - lo) * (i + 1) / (k + 1)) for i in range(k)]
        res = defaultdict(list)
        for (pt, r, lam), e in pool.map(cal_eval, jobs):
            res[(pt, r)].append((lam, e))
        for kk, pts in res.items():
            lo, hi, tgt = br[kk]
            pts.sort()
            above = [l for l, e in pts if e > tgt]
            below = [l for l, e in pts if e <= tgt]
            nlo = max(above) if above else lo
            nhi = min([l for l in below if l > nlo], default=hi)
            br[kk] = [nlo, nhi, tgt]
        print(f"calibration round {rnd + 1}/{rounds} done", flush=True)
    return {f"{key(pt)}:{r}": (lo + hi) / 2 for (pt, r), (lo, hi, _) in br.items()}


def run_one(job):
    grid, pt, rule, seed, lam, periods = job
    ch, td, C, z = pt
    row = dict(grid=grid, channel=ch, TD=td, C=C, z=z, rule=rule, seed=seed, lam=round(lam, 6))
    row.update(run_sim(flags(pt, rule, lam, seed, horizon(td, periods))))
    print(f"[{key(pt)} {rule} s{seed}] rc={row['rc']} SAT={row.get('SAT')} HR={row.get('HR')}",
          flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grid", choices=["explore", "confirm", "calu", "fig"], required=True)
    ap.add_argument("--workers", type=int, default=50)
    ap.add_argument("--channel", default="wide")
    ap.add_argument("--C", type=int, default=6)
    ap.add_argument("--z", type=float, default=0.8)
    ap.add_argument("--tds", nargs="+", type=int, default=[20, 100, 200, 500, 1000, 2000, 6000])
    a = ap.parse_args()

    if a.grid == "explore":
        pts = [(ch, 500, C, z) for ch in CHANNELS for C in [2, 4, 6, 10, 16]
               for z in [0.4, 0.8, 1.2]]
        seeds, periods = list(range(1, 6)), 50
    elif a.grid == "calu":
        pts = [("wide", td, C, z) for td in [500, 1000, 2000] for C in [3, 4, 5]
               for z in [0.6, 0.8]]
        seeds, periods = list(range(1, 21)), 20
    elif a.grid == "fig":
        pts = sorted({pt for row in FIG_ROWS.values() for pt in row}, key=str)
        seeds, periods = list(range(1, 21)), 20
    else:
        pts = [(a.channel, td, a.C, a.z) for td in a.tds]
        seeds, periods = list(range(1, 21)), 20
    runs_csv = OUT / (f"caching_tdgrid_{a.grid}_runs.csv" if a.grid in ("explore", "calu", "fig") else
                      f"caching_tdgrid_confirm_{a.channel}_C{a.C}_z{a.z}_runs.csv")
    lam_json = OUT / "caching_tdgrid_lambda.json"   # shared: a point calibrated once is reused

    state = json.loads(lam_json.read_text()) if lam_json.exists() else {}
    targets, lams = state.get("targets", {}), state.get("lambdas", {})

    def save():
        state.update(targets=targets, lambdas=lams)      # keeps "rematched" (rematch_tdgrid.py)
        lam_json.write_text(json.dumps(state, indent=2, sort_keys=True))

    need = [(pt, s) for pt in pts for s in range(1, 6) if key(pt) not in targets]
    if need:
        print(f"measuring {len(need)} target-energy runs", flush=True)
        acc = {}
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            for pt, e in pool.map(target_run, need):
                acc.setdefault(pt, []).append(e)
        for pt, es in acc.items():
            targets[key(pt)] = st.mean(v for v in es if v == v)
        save()

    cal = [(pt, r, targets[key(pt)]) for pt in pts for r in RULES
           if f"{key(pt)}:{r}" not in lams]
    if cal:
        print(f"calibrating {len(cal)} lambdas", flush=True)
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            lams.update(calibrate_all(cal, pool))
        save()

    if a.grid == "fig" and not runs_csv.exists():
        # the calu grid ran the same flags (seeds, periods, lambdas) at its overlapping points
        src = OUT / "caching_tdgrid_calu_runs.csv"
        if src.exists():
            want = {key(pt) for pt in pts}
            rows = [dict(r, grid="fig") for r in csv.DictReader(open(src)) if r["rc"] == "0"
                    and key((r["channel"], int(r["TD"]), int(r["C"]), float(r["z"]))) in want]
            with open(runs_csv, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=KEYS, extrasaction="ignore")
                w.writeheader()
                w.writerows(rows)
            print(f"copied {len(rows)} runs from {src.name}", flush=True)

    done = set()
    if runs_csv.exists():
        with open(runs_csv) as f:
            done = {(r["channel"], r["TD"], r["C"], r["z"], r["rule"], r["seed"])
                    for r in csv.DictReader(f) if r["rc"] == "0"}
    jobs = [(a.grid, pt, r, s, lams[f"{key(pt)}:{r}"], periods)
            for pt in sorted(pts, key=lambda p: -p[1]) for r in RULES for s in seeds
            if (pt[0], str(pt[1]), str(pt[2]), str(pt[3]), r, str(s)) not in done]
    print(f"{len(jobs)} runs to do ({len(done)} already complete)", flush=True)
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futs = [pool.submit(run_one, j) for j in jobs]
        for i, fu in enumerate(as_completed(futs), 1):
            row = fu.result()
            new = not runs_csv.exists()
            with open(runs_csv, "a", newline="") as f:
                w = csv.DictWriter(f, fieldnames=KEYS, extrasaction="ignore")
                if new:
                    w.writeheader()
                w.writerow(row)
            if i % 50 == 0:
                print(f"--- {i}/{len(jobs)}", flush=True)
    print(f"wrote {runs_csv}")


if __name__ == "__main__":
    main()
