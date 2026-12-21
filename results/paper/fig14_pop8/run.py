"""fig:retention (Fig. 14) on the forwarding population N=50, C=200, gamma=0.05 (2026-11-24).

Every other flag is run_caching.flags' own (wide channel, T_D=20, R_D=10 T_D, store sizes,
bimodal links, world 1). One lambda, 0.005 (run_caching.FIXED_LAM), for all six rules: on this
population every rule saturates the one-probe radio (0.995-1.000 probes/minislot in the
3-seed probe, swap_setups/), so energy is matched without per-rule bisection; the realised
energy is recorded. 10 seeds (as the forwarding figures); seeds 1-3 are reused from
swap_setups/runs.csv, whose flags are identical. Plotted points only.
Appends to runs.csv as runs finish, and skips runs already there.
"""
import csv, sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness import run_sim
import run_caching as RC

HERE = Path(__file__).resolve().parent
OUTCSV = HERE / "runs.csv"
POP = dict(nProducers=50, nConsumers=200, gamma=0.05)
LAM = RC.FIXED_LAM
SEEDS = list(range(1, 11))
RULES = ("calu", "lu", "lru", "lfu", "cfpc", "pfc")
ROWS = {"cap_long": [1, 2, 3, 4, 6, 8, 10], "link_sweep": [0.35, 0.5, 0.65, 0.8],
        "skew_sweep": [0.2, 0.4, 0.6, 0.8, 1.0]}
KEYS = ["figure", "X", "rule", "seed", "lam"] + [k for k in RC.KEYS if k not in ("figure", "X", "rule", "seed", "lam")]

def flags(fig, x, rule, seed):
    f = RC.flags(fig, x, rule, LAM, seed); f.update(POP); return f

def job(fig, x, rule, seed):
    r = run_sim(flags(fig, x, rule, seed)); r.update(figure=fig, X=x, rule=rule, seed=seed, lam=LAM)
    return {k: r.get(k, "") for k in KEYS}

def have():
    if not OUTCSV.exists(): return set()
    return {(r["figure"], float(r["X"]), r["rule"], int(r["seed"])) for r in csv.DictReader(open(OUTCSV)) if r["rc"] == "0"}

if __name__ == "__main__":
    if not OUTCSV.exists():
        with open(OUTCSV, "w", newline="") as fh:
            csv.DictWriter(fh, fieldnames=KEYS).writeheader()
        # seed the file with the identical 3-seed runs of swap_setups/
        with open(OUTCSV, "a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=KEYS)
            for r in csv.DictReader(open(HERE.parent / "swap_setups" / "runs.csv")):
                if r["fig"] == "fig14" and r["rc"] == "0":
                    r = dict(r, figure=r["row"], rule=r["arm"], lam=LAM)
                    w.writerow({k: r.get(k, "") for k in KEYS})
    done = have()
    jobs = [(f, x, r, s) for f, xs in ROWS.items() for x in xs for r in RULES for s in SEEDS
            if (f, float(x), r, s) not in done]
    print(f"{len(done)} reused, {len(jobs)} to run", flush=True)
    with ProcessPoolExecutor(max_workers=int(sys.argv[1])) as ex, open(OUTCSV, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=KEYS)
        futs = [ex.submit(job, *j) for j in jobs]
        for i, f in enumerate(as_completed(futs), 1):
            w.writerow(f.result()); fh.flush()
            if i % 25 == 0 or i == len(jobs):
                print(f"--- {i}/{len(jobs)}", flush=True)
    print("done")
