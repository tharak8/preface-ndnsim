"""E2 -- Cost of learning (headline experiment): oracle-parameter PreFACE,
learning PreFACE (cold start, uninformative priors: N_D_ESTIMATOR="postsuccess"
means d_hat AND n_hat both start at D_HAT_PRIOR=0.5 with no held-awake
configuration phase at all -- Change 2 removed the config-phase subsidy;
rho_hat starts at 0), FRESH, and LA, over the same T_SLOTS=20000 horizon.
Metrics reported cumulatively (not steady-state) so the learning transient is
visible -- this experiment is explicitly the one place the transient is the
result, not something to warm up past.

LAM calibration: LAM=2.0 in the suite default is only ever a *default*,
calibrated in the original notebook for oracle information via bisection
(calibrate_lambda). Reusing it unmodified for a policy whose belief products
are systematically smaller/noisier during cold start silently starves it of
its energy budget. So LAM is calibrated separately per policy (oracle, fresh,
learned) to the same TARGET_ENERGY, once at seed=0, exactly as the original
notebook already does for proposed-vs-FRESH; LA has no LAM/energy budget
(matches existing convention, treated as an uncalibrated reference floor).

Change 1 (root-defect fix, period-held duty-cycle state) moves these numbers
substantially from the pre-audit run -- see FINDINGS.md for the diff. Change 4:
every error column is now a (SEM, CI95) pair.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, LA, LEARNED, ORACLE, calibrate_lambda, run_simulation
from preface.world import make_world

from .common import N_SEEDS_DEFAULT, series_dual, write_csv

N_SEEDS = N_SEEDS_DEFAULT
TARGET_ENERGY = 2.0  # matches the original notebook's baseline calibration target


def checkpoint_grid(T_SLOTS: int) -> list[int]:
    pts = np.unique(np.round(np.logspace(np.log10(200), np.log10(T_SLOTS), 25)).astype(int)).tolist()
    if pts[-1] != T_SLOTS:
        pts.append(T_SLOTS)
    return pts


def main():
    base_cfg = forwarding_suite()
    world = make_world(base_cfg, np.random.default_rng(0))
    checkpoints = checkpoint_grid(base_cfg.T_SLOTS)

    learned_cfg = base_cfg.with_(EXPLORE="epsilon")

    lam_oracle = calibrate_lambda(base_cfg, world, ORACLE, TARGET_ENERGY, seed=0)
    lam_fresh = calibrate_lambda(base_cfg, world, FRESH, TARGET_ENERGY, seed=0)
    lam_learned = calibrate_lambda(learned_cfg, world, LEARNED, TARGET_ENERGY, seed=0)
    print(f"calibrated LAM: oracle={lam_oracle:.4f} fresh={lam_fresh:.4f} learned={lam_learned:.4f}")

    policy_cfgs = {
        "oracle": (base_cfg.with_(LAM=lam_oracle), ORACLE),
        "learned": (learned_cfg.with_(LAM=lam_learned), LEARNED),
        "fresh": (base_cfg.with_(LAM=lam_fresh), FRESH),
        "la": (base_cfg, LA),  # LA has no LAM/budget concept -- uncalibrated reference floor
    }

    results = {name: [] for name in policy_cfgs}
    for name, (cfg, spec) in policy_cfgs.items():
        for seed in range(N_SEEDS):
            out = run_simulation(cfg, world, spec, seed=seed, checkpoint_slots=checkpoints)
            results[name].append({t: s for t, s in out["checkpoints"]})
        print(f"{name}: {N_SEEDS} seeds done")

    metric_map = {"SAT": "SAT", "HR": "HR", "J": "J_norm"}
    for out_name, key in metric_map.items():
        rows = []
        for t in checkpoints:
            row = [t]
            for name in ("oracle", "learned", "fresh", "la"):
                vals = [results[name][s][t] for s in range(N_SEEDS)]
                mean, se, ci95 = series_dual(vals, key)
                row += [mean, se, ci95]
            rows.append(row)
        headers = ["X_slots"]
        for name in ("oracle", "learned", "fresh", "la"):
            headers += [f"Y_{name}", f"Y_{name}_error", f"Y_{name}_ci95"]
        write_csv(f"forwarding/2026_1learning_{out_name}_vs_oracle.csv", headers, rows)

    regret_rows = []
    for t in checkpoints:
        diffs = [{"regret": results["oracle"][s][t]["J"] - results["learned"][s][t]["J"]} for s in range(N_SEEDS)]
        mean, se, ci95 = series_dual(diffs, "regret")
        regret_rows.append([t, mean, se, ci95])
    write_csv("forwarding/2026_1learning_regret.csv",
              ["X_slots", "Y_regret", "Y_regret_error", "Y_regret_ci95"], regret_rows)

    final_sat = {name: float(np.mean([results[name][s][base_cfg.T_SLOTS]["SAT"] for s in range(N_SEEDS)]))
                 for name in policy_cfgs}
    print("final cumulative SAT:", final_sat)


if __name__ == "__main__":
    main()
