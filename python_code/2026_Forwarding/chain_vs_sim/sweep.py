import csv, time
from chain import Setup, evaluate
from sim import simulate

BASE = dict(N=4, K=2, gamma=0.6, z=0.8, w=[0.5, 0.7, 0.6, 0.8], ell=[0.9, 0.6, 0.8, 0.7],
            cap=2, T_D=8, lam=0.0)
SWEEPS = {
    "lam": [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0],
    "cap": [0, 1, 2, 3, 4],
    "T_D": [2, 3, 4, 5, 6, 7, 8, 9, 10],
    "z":   [0.0, 0.4, 0.8, 1.2, 1.6, 2.0],
}
PERIODS = 200000
SEEDS = 5
import numpy as np
with open("chain_vs_sim.csv", "w", newline="") as f:
    wr = csv.writer(f)
    wr.writerow(["sweep", "x", "src", "E", "SAT", "HR", "J", "seE", "seSAT", "seHR", "seJ"])
    for sw, xs in SWEEPS.items():
        for k, x in enumerate(xs):
            S = Setup(**{**BASE, sw: x})
            t0 = time.time()
            ex = evaluate(S)
            runs = [simulate(S, PERIODS, 1000 * k + r + hash(sw) % 997) for r in range(SEEDS)]
            mc = {m: np.mean([u[m] for u in runs]) for m in ("E", "SAT", "HR", "J")}
            se = {m: np.std([u[m] for u in runs], ddof=1) / np.sqrt(SEEDS) for m in ("E", "SAT", "HR", "J")}
            wr.writerow([sw, x, "chain"] + [ex[m] for m in ("E", "SAT", "HR", "J")] + [0] * 4)
            wr.writerow([sw, x, "sim"] + [mc[m] for m in ("E", "SAT", "HR", "J")] + [se[m] for m in ("E", "SAT", "HR", "J")])
            f.flush()
            print(sw, x, {m: f"{ex[m]:.4f}/{mc[m]:.4f}" for m in ("E", "SAT", "HR", "J")},
                  f"{time.time()-t0:.1f}s", flush=True)
