import sys, json
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding")
import numpy as np
from pacer.config import forwarding_suite
from pacer.world import make_world
from pacer.engine import run_simulation, ORACLE, FRESH

T_SLOTS = 2000          # reduced horizon, matches the ndnSIM smoke sweep
CACHE_VALUES = [1, 10, 30, 50]
SEEDS = [0, 1]
LAM_PROPOSED = 1.5930   # from experiments/run_r18_fill_grid.py (calibrated at forwarding_suite's
LAM_FRESH = 12.2131     # full T_SLOTS=20000, target energy 2.0 -- reused as-is here)

rows = []
for ch in CACHE_VALUES:
    cfg = forwarding_suite(T_SLOTS=T_SLOTS, C_H=ch)
    for arm, lam in (("proposed", LAM_PROPOSED), ("fresh", LAM_FRESH)):
        spec = ORACLE if arm == "proposed" else FRESH
        sats, mean_energy = [], []
        for s in SEEDS:
            world = make_world(cfg, np.random.default_rng(1000 + s))  # world seed independent of run seed
            out = run_simulation(cfg.with_(LAM=lam), world, spec, seed=s)
            sats.append(out["SAT"])
            mean_energy.append(out["mean_energy"])
        rows.append(dict(C_H=ch, arm=arm, lam=lam, SAT_mean=float(np.mean(sats)),
                          SAT_seeds=sats, mean_energy=float(np.mean(mean_energy))))
        print(f"C_H={ch:3d} arm={arm:9s} lam={lam:8.4f} SAT={np.mean(sats):.4f} (seeds {sats})")

with open("/Users/tharak/ndnSIM/results/matched_check/python_side.json", "w") as f:
    json.dump(rows, f, indent=2)
