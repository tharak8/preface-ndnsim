"""R2 (review item 10) -- the learning comparison at a 25x longer horizon.

E2 ran to 20,000 slots = 500 duty-cycle periods, which is only ~500 (Z, M)
observations per producer even before the threshold rule declines to probe the
tail at all, so Corollary 2's 1/sqrt(R) convergence has barely started and the
learned-vs-FRESH comparison came out unresolved. This re-runs it to 500,000
slots (12,500 periods) and re-reports.

lambda is calibrated per policy at the short horizon (bisection at 500k slots
would cost 12 full-length runs per policy); the realised energy at full length
is recorded alongside the target so the calibration can be checked rather than
assumed.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, LA, LEARNED, ORACLE, run_simulation
from preface.world import make_world

from .common import write_csv
from .common_rev import N_WORKERS, agg, calibrate_parallel

from concurrent.futures import ProcessPoolExecutor

T_LONG = 500_000
N_SEEDS = 10
TARGET_ENERGY = 2.0
N_CHECKPOINTS = 25


def _task(args):
    cfg, world, policy, seed, checkpoints = args
    r = run_simulation(cfg, world, policy, seed=seed, checkpoint_slots=checkpoints)
    return [(t, s["SAT"], s["HR"], s["J_norm"]) for t, s in r["checkpoints"]], r["mean_energy"]


def main():
    cfg_short = forwarding_suite()
    world_short = make_world(cfg_short, np.random.default_rng(0))

    lam = {
        "oracle": calibrate_parallel(cfg_short, world_short, ORACLE, TARGET_ENERGY),
        "fresh": calibrate_parallel(cfg_short, world_short, FRESH, TARGET_ENERGY),
        "learned": calibrate_parallel(cfg_short.with_(EXPLORE="epsilon"), world_short, LEARNED, TARGET_ENERGY),
    }
    print(f"calibrated at T=20k: {lam}", flush=True)

    cfg = cfg_short.with_(T_SLOTS=T_LONG)
    world = make_world(cfg, np.random.default_rng(0))
    checkpoints = sorted(set(np.unique(np.geomspace(200, T_LONG, N_CHECKPOINTS).astype(int)).tolist()))

    specs = {
        "oracle": (cfg.with_(LAM=lam["oracle"]), ORACLE),
        "learned": (cfg.with_(LAM=lam["learned"], EXPLORE="epsilon"), LEARNED),
        "fresh": (cfg.with_(LAM=lam["fresh"]), FRESH),
        "la": (cfg, LA),
    }

    tasks, index = [], []
    for name, (c, p) in specs.items():
        for s in range(N_SEEDS):
            tasks.append((c, world, p, s, checkpoints))
            index.append(name)

    with ProcessPoolExecutor(max_workers=N_WORKERS) as ex:
        results = list(ex.map(_task, tasks, chunksize=1))

    traces: dict = {}
    energies: dict = {}
    for name, (trace, e) in zip(index, results):
        traces.setdefault(name, []).append(trace)
        energies.setdefault(name, []).append(e)

    for name in specs:
        print(f"{name}: realised energy {np.mean(energies[name]):.4f} (target {TARGET_ENERGY})", flush=True)

    for metric, col in ((1, "SAT"), (2, "HR"), (3, "J")):
        headers = ["X_slots"]
        for name in ("oracle", "learned", "fresh", "la"):
            headers += [f"Y_{name}", f"Y_{name}_error", f"Y_{name}_ci95"]
        rows = []
        for i, t in enumerate(checkpoints):
            row = [t]
            for name in ("oracle", "learned", "fresh", "la"):
                vals = [tr[i][metric] for tr in traces[name]]
                row += list(agg(vals))
            rows.append(row)
        write_csv(f"forwarding/2026_1learning_{col}_vs_oracle_long.csv", headers, rows)
        final = rows[-1]
        print(f"{col} @ {checkpoints[-1]}: oracle={final[1]:.4f} learned={final[4]:.4f}+-{final[5]:.4f} "
              f"fresh={final[7]:.4f}+-{final[8]:.4f} la={final[10]:.4f}", flush=True)
        se_learned, se_fresh = final[5], final[8]
        d = final[4] - final[7]
        ce = float(np.hypot(se_learned, se_fresh))
        print(f"    learned - fresh = {d:+.4f} ({d/ce:+.1f} combined errors)", flush=True)


if __name__ == "__main__":
    main()
