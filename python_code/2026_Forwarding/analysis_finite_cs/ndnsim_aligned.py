"""ndnSIM at the evaluate.py points with --stagger=false: every producer's duty-cycle period
starts at the same slot (one common macro slot, as in the paper's system model and in
preface/engine.py). Everything else as the paper's retention_matched runs (B = 1, same lambda,
world and traffic seeds). Writes ndnsim_aligned.csv.

    PREFACE_BIN=.../results/paper/bin/sim-v10 python3 ndnsim_aligned.py [--seeds 20] [--Ks 1 2 ...]
"""
import argparse, csv, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "results" / "paper"))
from harness import run_sim          # noqa: E402
import run_caching as RC             # noqa: E402

FIELDS = ("rc", "issued", "served", "hits", "SAT", "HR", "J", "RToF", "probes", "error")

def one(job):
    fig, K, rule, lam, seed = job
    f = RC.flags(fig, K, rule, lam, seed)
    f["stagger"] = "false"
    r = run_sim(f)
    print(f"{fig} K={K} {rule} s{seed} rc={r['rc']} SAT={r.get('SAT')} RToF={r.get('RToF')}", flush=True)
    return dict(figure=fig, K=K, rule=rule, seed=seed, lam=lam, **{k: r.get(k) for k in FIELDS})

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--figure", default="retention_matched")
    ap.add_argument("--Ks", type=int, nargs="+", default=list(range(1, 11)))
    ap.add_argument("--out", default="ndnsim_aligned.csv")
    ap.add_argument("--workers", type=int, default=50)
    a = ap.parse_args()
    lams = json.loads((REPO / "results/paper/caching_lambda.json").read_text())["lambdas"]
    jobs = [(a.figure, K, rule, lams[f"{a.figure}:{K}:{rule}"], s)
            for K in a.Ks for rule in ("lu", "calu") for s in range(1, a.seeds + 1)]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        rows = list(pool.map(one, jobs))
    with open(HERE / a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
