"""Python reference at 30 seeds over the same reduced-scale cache sweep, so the ndnSIM
comparison can be made against a mean with a real confidence interval instead of 2 draws."""
import sys, json
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding")
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from preface.config import forwarding_suite
from preface.world import make_world
from preface.engine import run_simulation, ORACLE, FRESH

T_SLOTS, NSEEDS = 2000, 30
LAM = {"proposed": 1.5930, "fresh": 12.2131}

def one(job):
    ch, arm, s = job
    cfg = forwarding_suite(T_SLOTS=T_SLOTS, C_H=ch)
    world = make_world(cfg, np.random.default_rng(1000 + s))
    out = run_simulation(cfg.with_(LAM=LAM[arm]), world, ORACLE if arm == "proposed" else FRESH, seed=s)
    return dict(figure="cache", X=ch, arm=arm, seed=s, SAT=out["SAT"], HR=out["HR"],
                issued=out["issued"], served=out["served"], hits=out["hits"],
                probes=out.get("energy_spent"), mean_energy=out.get("mean_energy"),
                mean_delay=out.get("mean_delay"),
                episodes_started=out["episodes_started"], episodes_fetched=out["episodes_fetched"],
                episodes_gave_up=out["episodes_gave_up"], probe_success_rate=out.get("probe_success_rate"))

if __name__ == "__main__":
    jobs = [(ch, arm, s) for ch in [1, 2, 5, 10, 15, 20, 30, 50]
            for arm in ("proposed", "fresh") for s in range(NSEEDS)]
    with ProcessPoolExecutor(max_workers=12) as pool:
        rows = list(pool.map(one, jobs))
    json.dump(rows, open("/Users/tharak/ndnSIM/results/matched_check_v2/python_30seed.json", "w"), indent=1)
    print("wrote", len(rows), "rows")
