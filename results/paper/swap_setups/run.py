"""Exploratory (2026-11-24): each figure on the other figure's population, nothing else changed.

fig8  : fig:case1 rows (link, skew z>=0.2) with N=100, C=50, gamma=0.02; store 120 (K >= N, Case 1).
        All arms at E*=1 (lambda = CEILING_LAM; LA 2.0), exactly as make_case1/spec define the rows.
fig14 : fig:retention rows (cap_long, link_sweep, skew_sweep) with N=50, C=200, gamma=0.05; every
        other flag from run_caching.flags. One lambda (0.005) for all six rules; realised energy
        is recorded to show the match. 3 seeds. Writes runs.csv here only.
"""
import csv, sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness import flags_for, run_sim, CEILING_LAM
from spec import FIGURES as F8, LINK_X, SKEW_X
import run_caching as RC

HERE = Path(__file__).resolve().parent
SEEDS = [1, 2, 3]
POP8 = dict(nProducers=100, nConsumers=50, gamma=0.02, cacheSize=120)
POP14 = dict(nProducers=50, nConsumers=200, gamma=0.05)
LAM8 = {"proposed": CEILING_LAM, "fresh": CEILING_LAM, "la": 2.0, "best-route": CEILING_LAM}
RULES = ("calu", "lu", "lru", "lfu", "cfpc", "pfc")
ROWS14 = {"cap_long": [1, 2, 3, 4, 6, 8, 10], "link_sweep": [0.35, 0.5, 0.65, 0.8],
          "skew_sweep": [0.2, 0.4, 0.6, 0.8, 1.0]}
ROWS8 = {"case1_link": LINK_X, "case1_skew_e1": [x for x in SKEW_X if x >= 0.2]}

def job(fig, row, x, arm, seed):
    if fig == "fig14":
        f = RC.flags(row, x, arm, 0.005, seed); f.update(POP14)
    else:
        over = dict(F8[row]["overrides"](x)); over.update(POP8)
        f = flags_for(arm, LAM8[arm], seed, **over)
    r = run_sim(f); r.update(fig=fig, row=row, X=x, arm=arm, seed=seed)
    return r

if __name__ == "__main__":
    jobs = [("fig14", row, x, a, s) for row, xs in ROWS14.items() for x in xs for a in RULES for s in SEEDS]
    jobs += [("fig8", row, x, a, s) for row, xs in ROWS8.items() for x in xs
             for a in ("proposed", "fresh", "la", "best-route") for s in SEEDS]
    rows = []
    with ProcessPoolExecutor(max_workers=int(sys.argv[1])) as ex:
        futs = [ex.submit(job, *j) for j in jobs]
        for i, f in enumerate(as_completed(futs), 1):
            rows.append(f.result())
            if i % 25 == 0 or i == len(jobs):
                print(f"--- {i}/{len(jobs)}", flush=True)
    keys = ["fig", "row", "X", "arm", "seed"] + sorted({k for r in rows for k in r} - {"fig", "row", "X", "arm", "seed"})
    with open(HERE / "runs.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(rows)
    print("wrote", HERE / "runs.csv")
