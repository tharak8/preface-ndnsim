"""Python-side reference points for the 3 tractable sweep figures (cache, energy,
producers), computed at the SAME reduced T_SLOTS/seeds as the matched ndnSIM sweep
(run_all_sweeps.py) so the two are a fair apples-to-apples comparison -- not a
comparison against the paper's own full-scale (T_SLOTS=20000, N_SEEDS=10) CSVs, which
were run at a different horizon and would confound "does the port match the model" with
"does a short run match a long one"."""
import sys, json
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding")
import numpy as np
from preface.config import forwarding_suite
from preface.world import make_world
from preface.engine import run_simulation, ORACLE, FRESH

T_SLOTS = 2000
SEEDS = [0, 1]
LAM_PROPOSED = 1.5930
LAM_FRESH = 12.2131

rows = []


def do_sweep(name, param, values, extra=None):
    for val in values:
        cfg = forwarding_suite(T_SLOTS=T_SLOTS, **{param: val}, **(extra or {}))
        for arm, lam in (("proposed", LAM_PROPOSED), ("fresh", LAM_FRESH)):
            spec = ORACLE if arm == "proposed" else FRESH
            sats, hrs = [], []
            for s in SEEDS:
                world = make_world(cfg, np.random.default_rng(1000 + s))
                out = run_simulation(cfg.with_(LAM=lam), world, spec, seed=s)
                sats.append(out["SAT"])
                hrs.append(out["HR"])
            row = dict(figure=name, X=val, arm=arm, lam=lam,
                       SAT_mean=float(np.mean(sats)), HR_mean=float(np.mean(hrs)),
                       SAT_seeds=sats, HR_seeds=hrs)
            rows.append(row)
            print(name, val, arm, "SAT=%.4f HR=%.4f" % (row["SAT_mean"], row["HR_mean"]))


do_sweep("cache", "C_H", [1, 2, 5, 10, 15, 20, 30, 50])
do_sweep("energy", "B", [1, 2, 3, 5, 7, 10], extra=dict(C_H=10))
do_sweep("producers", "N", [10, 20, 30, 50], extra=dict(C_H=10))

with open("/Users/tharak/ndnSIM/results/matched_check/python_side_full.json", "w") as f:
    json.dump(rows, f, indent=2)
print(f"\nWrote {len(rows)} rows")
