"""Fig. 14 (fig:retention) rows in the Python engine (preface/engine.py) at R_D = T_D.

Retention suite (config.caching_suite) with R_D=None (copies expire with their period) and
B=1 (one probe per minislot). Rules: LRU, LFU, CFPC, LU, CALU (the engine has no PFC).
Each rule's price is bisected to LU's realized energy at lambda=0.005 (as the paper's suite).
"""
import csv, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding")
from preface.config import caching_suite
from preface.engine import ORACLE, run_simulation
from preface.world import make_world

RULES = ["lru", "lfu", "cfpc", "lu", "calu"]
SEEDS = list(range(1, 11))
FIXED_LAM = 0.005
ROWS = ([("cap", K, dict(C_H=K)) for K in [1, 2, 3, 4, 6, 8, 10]]
        + [("link", b, dict(C_H=6, N_LINK_HIGH=b)) for b in [0.35, 0.5, 0.65, 0.8]]
        + [("skew", z, dict(C_H=6, S=z)) for z in [0.2, 0.4, 0.6, 0.8, 1.0]])

RD = None if len(sys.argv) < 2 or sys.argv[1] == "none" else int(sys.argv[1])
TD = 20 if len(sys.argv) < 3 else int(sys.argv[2])

def cfg_of(over, rule, lam):
    return caching_suite().with_(T_D=TD, R_D=RD, B=1.0, RETENTION=rule, LAM=lam, **over)

def energy(over, rule, lam, seeds=(0, 100, 200)):
    c = cfg_of(over, rule, lam); w = make_world(c, np.random.default_rng(0))
    return float(np.mean([run_simulation(c, w, ORACLE, seed=s)["mean_energy"] for s in seeds]))

def point(job):
    row, x, over = job
    target = energy(over, "lu", FIXED_LAM)
    out = []
    for rule in RULES:
        if rule == "lu":
            lam = FIXED_LAM
        else:
            lo, hi = 0.0, 0.05
            for _ in range(14):
                mid = (lo + hi) / 2
                if energy(over, rule, mid) > target: lo = mid
                else: hi = mid
            lam = (lo + hi) / 2
        c = cfg_of(over, rule, lam); w = make_world(c, np.random.default_rng(0))
        for s in SEEDS:
            r = run_simulation(c, w, ORACLE, seed=s)
            out.append(dict(row=row, X=x, rule=rule, seed=s, lam=lam, target=target,
                            SAT=r["SAT"], HR=r["HR"], J=r["J_norm"], E=r["mean_energy"]))
    return out

if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=16) as ex:
        res = [r for chunk in ex.map(point, ROWS) for r in chunk]
    p = Path(__file__).with_name(("runs" if RD is None else f"runs_rd{RD}") + ("" if TD == 20 else f"_td{TD}") + ".csv")
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0])); w.writeheader(); w.writerows(res)
    print("wrote", p, len(res))
