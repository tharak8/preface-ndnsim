"""Retention rules with link quality independent of popularity (reviewer check, 2026-12-19).

fig:retention and tab:cachegrid assign the links by popularity rank (--linkBimodal: the most
popular items sit on the weakest links). Here the links are drawn uniformly per producer,
independently of popularity (--linkBimodal=false, the draw of every forwarding figure), at the
centre of fig:retention (T_D=2000, C=3, z=0.8), on the wide channel [0.01, 0.8] and the nominal
channel [0.5, 0.95], with plain Zipf (f=0) and the figure's tie (f=0.75). Everything else is
run_tie.py's protocol, reused unchanged: matched energy, 20 seeds x 20 periods, rematch.

    DYLD_LIBRARY_PATH=$PWD/bin/lib-v13 \
    PREFACE_BIN=$PWD/bin/sim-v13/ns3.35-ndn-preface-simulation-optimized \
        python3 run_indep.py --workers 54 --set indep

---- original run_tie.py docstring ----
Tied popularity: the top fraction f of items share one popularity (--popTieTop, sim-v13+).

At z=0.8 on the wide channel ell_n in [0.01, 0.8], the f*N most popular items are flattened to
their mean Zipf mass. LU's utility d_c (T_D - t) then cannot separate those items' copies, and
CALU's 1/ell_n decides; f=0 is plain Zipf, f=1 uniform. All six rules at matched energy (the
calibration of run_caching_tdgrid.py: LU's energy at the reference price, each rule's lambda
bracketed on seed 1), 20 seeds x 20 periods, then the energy rematch of rematch_tdgrid.py on
seeds 1-5 until every (point, rule) is within TOL of its target.

    PREFACE_BIN=$PWD/bin/sim-v13/ns3.35-ndn-preface-simulation-optimized \
        python3 run_tie.py --workers 50
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import run_caching_tdgrid as g
from harness import OUT, run_sim

_flags4 = g.flags


def flags5(pt, rule, lam, seed, slots):
    """pt = (channel, T_D, C, z, f); the module-level patch reaches the calibration helpers."""
    f = _flags4(pt[:4], rule, lam, seed, slots)
    f["popTieTop"] = pt[4]
    f["linkBimodal"] = "false"
    return f


g.flags = flags5

FS = [0.0, 0.1, 0.25, 0.5, 0.75, 1.0]
POINTS = ([("wide", 500, C, 0.8, f) for C in (3, 6) for f in FS] +
          [("wide", 2000, 3, 0.8, f) for f in (0.1, 0.25, 0.5, 0.75)])
# fig:retention redrawn with the top FIG_F of items tied: every point of its four rows
FIG_F = 0.75
FIG_POINTS = sorted({pt + (FIG_F,) for row in g.FIG_ROWS.values() for pt in row}, key=str)
# tab:cachegrid at the same tie: run_caching_tdgrid.py's calu grid (T_D x C x z)
GRID_POINTS = [("wide", td, C, z, FIG_F) for td in (500, 1000, 2000) for C in (3, 4, 5)
               for z in (0.6, 0.8)]
SEEDS, PERIODS, TOL, PROBE = list(range(1, 21)), 20, 1.5, list(range(1, 6))
RUNS = OUT / "indep_runs.csv"
LAM = OUT / "indep_lambda.json"
INDEP_POINTS = [(ch, 2000, 3, 0.8, f) for ch in ("wide", "op") for f in (0.0, 0.75)]
KEYS = ["channel", "TD", "C", "z", "f"] + g.KEYS[5:]


def ptof(r):
    return (r["channel"], int(r["TD"]), int(r["C"]), float(r["z"]), float(r["f"]))


def run(job):
    pt, rule, lam, seed = job
    row = dict(channel=pt[0], TD=pt[1], C=pt[2], z=pt[3], f=pt[4], rule=rule, seed=seed,
               lam=round(lam, 6))
    row.update(run_sim(flags5(pt, rule, lam, seed, g.horizon(pt[1], PERIODS))))
    if str(row.get("rc")) != "0":
        raise RuntimeError(f"{g.key(pt)} {rule} s{seed}: rc={row.get('rc')}")
    return row


def write(rows):
    with open(RUNS, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=KEYS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=50)
    ap.add_argument("--passes", type=int, default=2)
    ap.add_argument("--set", choices=["tie", "fig", "grid", "indep"], default="indep")
    a = ap.parse_args()
    points = {"tie": POINTS, "fig": FIG_POINTS, "grid": GRID_POINTS, "indep": INDEP_POINTS}[a.set]
    state = json.loads(LAM.read_text()) if LAM.exists() else {}
    targets, lams = state.setdefault("targets", {}), state.setdefault("lambdas", {})
    save = lambda: LAM.write_text(json.dumps(state, indent=2, sort_keys=True))  # noqa: E731

    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        need = [(pt, s) for pt in points for s in PROBE if g.key(pt) not in targets]
        if need:
            print(f"measuring {len(need)} target-energy runs", flush=True)
            acc = defaultdict(list)
            for pt, e in pool.map(g.target_run, need):
                acc[pt].append(e)
            for pt, es in acc.items():
                targets[g.key(pt)] = st.mean(v for v in es if v == v)
            save()
        cal = [(pt, r, targets[g.key(pt)]) for pt in points for r in g.RULES
               if f"{g.key(pt)}:{r}" not in lams]
        if cal:
            print(f"calibrating {len(cal)} lambdas", flush=True)
            lams.update(g.calibrate_all(cal, pool))
            save()

        rows = [r for r in csv.DictReader(open(RUNS)) if r["rc"] == "0"] if RUNS.exists() else []
        done = {(ptof(r), r["rule"], int(r["seed"])) for r in rows}
        # T_D=500 first: its answer comes in a third of the time
        jobs = [(pt, r, lams[f"{g.key(pt)}:{r}"], s)
                for pt in sorted(points, key=lambda p: (p[1], p[2], p[4])) for r in g.RULES
                for s in SEEDS if (pt, r, s) not in done]
        print(f"{len(jobs)} runs to do ({len(done)} already complete)", flush=True)
        for i, row in enumerate(pool.map(run, jobs), 1):
            rows.append({k: str(v) for k, v in row.items()})
            if i % 50 == 0 or i == len(jobs):
                write(rows)
                print(f"--- {i}/{len(jobs)}", flush=True)

        for pss in range(a.passes):
            by = defaultdict(dict)
            for r in rows:
                by[(ptof(r), r["rule"])][int(r["seed"])] = r
            off = []
            for (pt, rule), d in by.items():
                if pt not in points:
                    continue
                t = targets[g.key(pt)]
                e20 = st.mean(float(r["mean_energy_per_slot"]) for r in d.values())
                if abs(100 * (e20 - t) / t) > TOL:
                    off.append((pt, rule, float(d[1]["lam"]), t, d, e20))
            print(f"rematch pass {pss + 1}: {len(off)} pairs off by more than {TOL}%", flush=True)
            if not off:
                break
            e1 = {(pt, r): st.mean(float(d[s]["mean_energy_per_slot"]) for s in PROBE)
                  for pt, r, _, _, d, _ in off}
            l2 = {(pt, r): lam * (1.15 if e1[(pt, r)] > t else 0.85) if lam > 0 else 0.01
                  for pt, r, lam, t, _, _ in off}
            e2 = defaultdict(list)
            for row in pool.map(run, [(pt, r, l2[(pt, r)], s) for pt, r, *_ in off for s in PROBE]):
                e2[(ptof({k: str(v) for k, v in row.items()}), row["rule"])].append(
                    float(row["mean_energy_per_slot"]))
            new = {}
            for pt, r, lam, t, d, e20 in off:
                k, E2 = (pt, r), st.mean(e2[(pt, r)])
                aim = t + (e1[k] - e20)
                ls = l2[k] if abs(E2 - e1[k]) < 1e-9 else \
                    lam + (aim - e1[k]) * (l2[k] - lam) / (E2 - e1[k])
                new[k] = max(0.0, min(ls, 3 * max(lam, l2[k])))
                lams[f"{g.key(pt)}:{r}"] = new[k]
                print(f"  {g.key(pt)} {r}: lam {lam:.5f} -> {new[k]:.5f} "
                      f"(E {e20:.4f} vs {t:.4f})", flush=True)
            save()
            fresh = [{k: str(v) for k, v in row.items()} for row in
                     pool.map(run, [(pt, r, new[(pt, r)], s) for pt, r, *_ in off for s in SEEDS])]
            rows = [r for r in rows if (ptof(r), r["rule"]) not in new] + fresh
            write(rows)
    print(f"wrote {RUNS}")


if __name__ == "__main__":
    main()
