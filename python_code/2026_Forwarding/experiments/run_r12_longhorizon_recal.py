"""R12 (review item 17) -- the long-horizon learning comparison with lambda
calibrated AT the long horizon.

R2 calibrated at 20,000 slots and ran at 500,000, and the learned policy then
overspent its target by 20%. By the matched-energy standard applied everywhere
else in the paper that comparison is inadmissible, so it is redone here with
the bisection run at full length. Bisection is 10 iterations rather than 12
(each iteration is a 500k-slot run) and the three policies are calibrated
concurrently; the realised energies are reported so the calibration can be
checked rather than assumed.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, LA, LEARNED, ORACLE, run_simulation
from preface.world import make_world

from .common import write_csv
from .common_rev import N_WORKERS, agg

from concurrent.futures import ProcessPoolExecutor

T_LONG = 500_000
N_SEEDS = 5
TARGET_ENERGY = 2.0
N_CHECKPOINTS = 25
CALIB_ITERS = 10


def _energy(args):
    cfg, world, policy, lam = args
    return run_simulation(cfg.with_(LAM=lam), world, policy, seed=0)["mean_energy"]


def calibrate_concurrent(cfg, world, specs, target):
    """Bisect all policies at once: one process per policy per iteration."""
    lo = {k: 0.0 for k in specs}
    hi = {k: 50.0 for k in specs}
    with ProcessPoolExecutor(max_workers=min(len(specs), N_WORKERS)) as ex:
        for it in range(CALIB_ITERS):
            mids = {k: (lo[k] + hi[k]) / 2 for k in specs}
            tasks = [(specs[k][0], world, specs[k][1], mids[k]) for k in specs]
            energies = list(ex.map(_energy, tasks, chunksize=1))
            for k, e in zip(specs, energies):
                if e > target:
                    lo[k] = mids[k]
                else:
                    hi[k] = mids[k]
            print(f"  calib iter {it}: " + "  ".join(
                f"{k}: lam={mids[k]:.4f} E={e:.3f}" for k, e in zip(specs, energies)), flush=True)
    return {k: (lo[k] + hi[k]) / 2 for k in specs}


def _task(args):
    cfg, world, policy, seed, checkpoints = args
    r = run_simulation(cfg, world, policy, seed=seed, checkpoint_slots=checkpoints)
    return [(t, s["SAT"], s["HR"], s["J_norm"]) for t, s in r["checkpoints"]], r["mean_energy"]


def main():
    cfg = forwarding_suite().with_(T_SLOTS=T_LONG)
    world = make_world(cfg, np.random.default_rng(0))

    calib_specs = {
        "oracle": (cfg, ORACLE),
        "fresh": (cfg, FRESH),
        "learned": (cfg.with_(EXPLORE="epsilon"), LEARNED),
    }
    lam = calibrate_concurrent(cfg, world, calib_specs, TARGET_ENERGY)
    print(f"calibrated AT T={T_LONG}: {lam}", flush=True)

    specs = {
        "oracle": (cfg.with_(LAM=lam["oracle"]), ORACLE),
        "learned": (cfg.with_(LAM=lam["learned"], EXPLORE="epsilon"), LEARNED),
        "fresh": (cfg.with_(LAM=lam["fresh"]), FRESH),
        "la": (cfg, LA),
    }
    checkpoints = sorted(set(np.unique(np.geomspace(200, T_LONG, N_CHECKPOINTS).astype(int)).tolist()))

    tasks, index = [], []
    for name, (c, p) in specs.items():
        for s in range(N_SEEDS):
            tasks.append((c, world, p, s, checkpoints))
            index.append(name)
    with ProcessPoolExecutor(max_workers=N_WORKERS) as ex:
        results = list(ex.map(_task, tasks, chunksize=1))

    traces, energies = {}, {}
    for name, (trace, e) in zip(index, results):
        traces.setdefault(name, []).append(trace)
        energies.setdefault(name, []).append(e)
    for name in specs:
        print(f"{name}: realised energy {np.mean(energies[name]):.4f} (target {TARGET_ENERGY})", flush=True)

    for mi, col in ((1, "SAT"), (2, "HR"), (3, "J")):
        headers = ["X_slots"]
        for name in ("oracle", "learned", "fresh", "la"):
            headers += [f"Y_{name}", f"Y_{name}_error", f"Y_{name}_ci95"]
        rows = []
        for i, t in enumerate(checkpoints):
            row = [t]
            for name in ("oracle", "learned", "fresh", "la"):
                row += list(agg([tr[i][mi] for tr in traces[name]]))
            rows.append(row)
        write_csv(f"forwarding/2026_1learning_{col}_vs_oracle_long.csv", headers, rows)
        f = rows[-1]
        ce = float(np.hypot(f[5], f[8]))
        print(f"{col} @ {checkpoints[-1]}: oracle={f[1]:.4f} learned={f[4]:.4f}+-{f[5]:.4f} "
              f"fresh={f[7]:.4f}+-{f[8]:.4f} la={f[10]:.4f} | learned-fresh={f[4]-f[7]:+.4f} "
              f"({(f[4]-f[7])/ce:+.1f} combined errors)", flush=True)


if __name__ == "__main__":
    main()
