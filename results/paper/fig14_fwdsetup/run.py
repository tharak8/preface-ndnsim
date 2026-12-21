"""Quick check (2026-11-24): fig:retention's six rules on the FULL forwarding setup.

harness.BASE (N=50, C=200, gamma=0.05, T_D=40, C_H=10, links U[0.5,0.95], duty U[0.3,0.9],
world 1) with only the retention rule and lambda=0.005 changed. Rows, 3 points each:
cap (C_H), link (Fig. 8's axis: beta ~ U[x-0.45, x]), skew (z). Two variants:
  A "fwd":    R_D unset (credit = content lifetime), exactly the forwarding figures;
  B "fwd_rd": plus R_D = 10 T_D, the retention suite's long retention.
3 seeds. A is queued first.
"""
import csv, sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness import BASE, run_sim

HERE = Path(__file__).resolve().parent; OUTCSV = HERE / "runs.csv"
RULES = ("calu", "lu", "lru", "lfu", "cfpc", "pfc"); SEEDS = [1, 2, 3]
ROWS = {"cap": ([2, 6, 10], lambda x: dict(cacheSize=x)),
        "link": ([0.5, 0.7, 0.95], lambda x: dict(linkLow=round(x - 0.45, 2), linkHigh=x)),
        "skew": ([0.2, 0.6, 1.0], lambda x: dict(zipfS=x))}
VARIANTS = {"fwd": {}, "fwd_rd": dict(rdSlots=10 * BASE["tdSlots"])}

def job(var, row, x, rule, seed):
    f = dict(BASE); f.update(ROWS[row][1](x)); f.update(VARIANTS[var])
    f.update(cachePolicy=rule, demandWeighted="true", worldSeed=1, trafficSeed=seed, rngRun=seed, **{"lambda": 0.005})
    r = run_sim(f); r.update(variant=var, row=row, X=x, rule=rule, seed=seed); return r

KEYS = ["variant", "row", "X", "rule", "seed", "rc", "wall_s", "issued", "served", "hits", "SAT", "HR", "J",
        "RToF", "mean_energy_per_slot", "error"]
if __name__ == "__main__":
    jobs = [(v, row, x, r, s) for v in VARIANTS for row, (xs, _) in ROWS.items() for x in xs for r in RULES for s in SEEDS]
    with ProcessPoolExecutor(max_workers=int(sys.argv[1])) as ex, open(OUTCSV, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=KEYS); w.writeheader()
        futs = [ex.submit(job, *j) for j in jobs]
        for i, fu in enumerate(as_completed(futs), 1):
            r = fu.result(); w.writerow({k: r.get(k, "") for k in KEYS}); fh.flush()
            if i % 27 == 0 or i == len(jobs): print(f"--- {i}/{len(jobs)}", flush=True)
    print("done")
