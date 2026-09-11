"""E4 -- Exploration variants. Run across a world with some small d_i values
(0.05-0.15) mixed in with the suite's normal range, where incomplete learning
is most likely to bite: D_LOW is widened to 0.05 (from the forwarding suite's
default 0.3) while everything else stays at suite defaults. LAM is calibrated
separately per variant to the same target energy, so differences reflect the
remedy itself, not an energy-budget mismatch.

Change 3 adds a fourth variant, "identify": a deterministic remedy (not
probabilistic like epsilon) that forces a second probe on any pending
producer stuck at exactly one pre-confirmation probe this period with no
success yet, until it reaches M>=2 at least once -- targeting identifiability
specifically, since under joint estimation (N_D_ESTIMATOR="postsuccess", the
default here) a producer the threshold cuts to M=1 is *permanently*
unidentifiable, not just slow to converge. Reports, per variant, the fraction
of ranks reaching M>=2 (state.M_ge_2_achieved, exposed as out["frac_M_ge_2"])
alongside the existing final-SAT numbers.

Change 4: every error column is now a (SEM, CI95) pair -- Y_*_error is SEM,
Y_*_ci95 is the previous CI-half-width meaning of Y_*_error.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import LEARNED, ORACLE, calibrate_lambda, run_simulation
from preface.metrics import rmse

from .common import N_SEEDS_DEFAULT, series_dual, write_csv
from preface.world import make_world

N_SEEDS = N_SEEDS_DEFAULT
TARGET_ENERGY = 2.0
VARIANTS = ["none", "floor", "epsilon", "identify"]


def checkpoint_grid(T_SLOTS: int) -> list[int]:
    pts = np.unique(np.round(np.logspace(np.log10(200), np.log10(T_SLOTS), 25)).astype(int)).tolist()
    if pts[-1] != T_SLOTS:
        pts.append(T_SLOTS)
    return pts


def main():
    # widen D_LOW to 0.05 so small-d_i producers (0.05-0.15) are present, per the spec
    base_cfg = forwarding_suite(D_LOW=0.05, D_HIGH=0.9)
    world = make_world(base_cfg, np.random.default_rng(0))
    checkpoints = checkpoint_grid(base_cfg.T_SLOTS)
    n_small_d = int(np.sum(world.D_TRUE < 0.15))
    print(f"world has {n_small_d}/{base_cfg.N} producers with D_TRUE < 0.15")

    lam_oracle = calibrate_lambda(base_cfg, world, ORACLE, TARGET_ENERGY, seed=0)
    oracle_runs = [run_simulation(base_cfg.with_(LAM=lam_oracle), world, ORACLE, seed=s,
                                   checkpoint_slots=checkpoints) for s in range(N_SEEDS)]
    oracle_cp = [{t: s for t, s in r["checkpoints"]} for r in oracle_runs]
    oracle_sat_by_t = {t: float(np.mean([oracle_cp[s][t]["SAT"] for s in range(N_SEEDS)])) for t in checkpoints}

    variant_results = {}
    for variant in VARIANTS:
        vcfg = base_cfg.with_(EXPLORE=variant)
        lam = calibrate_lambda(vcfg, world, LEARNED, TARGET_ENERGY, seed=0)
        vcfg = vcfg.with_(LAM=lam)
        runs = [run_simulation(vcfg, world, LEARNED, seed=s, checkpoint_slots=checkpoints) for s in range(N_SEEDS)]
        variant_results[variant] = runs
        print(f"{variant}: LAM={lam:.4f} final SAT={np.mean([r['SAT'] for r in runs]):.4f} "
              f"frac_M_ge_2={np.mean([r['frac_M_ge_2'] for r in runs]):.3f}")

    # --- 2026_1learning_exploration.csv: cumulative SAT vs. slots ---
    rows = []
    for t in checkpoints:
        row = [t]
        for variant in VARIANTS:
            cps = [{tt: s for tt, s in r["checkpoints"]} for r in variant_results[variant]]
            vals = [cps[s][t] for s in range(N_SEEDS)]
            mean, se, ci95 = series_dual(vals, "SAT")
            row += [mean, se, ci95]
        row.append(oracle_sat_by_t[t])
        rows.append(row)
    headers = ["X_slots"]
    for variant in VARIANTS:
        headers += [f"Y_{variant}", f"Y_{variant}_error", f"Y_{variant}_ci95"]
    headers.append("Y_oracle")
    write_csv("forwarding/2026_1learning_exploration.csv", headers, rows)

    # --- 2026_1learning_exploration_cost.csv ---
    cost_rows = []
    for variant in VARIANTS:
        runs = variant_results[variant]
        sat_mean, sat_se, sat_ci95 = series_dual(runs, "SAT")
        energy_overhead = float(np.mean([r["exploration_energy_per_slot"] for r in runs]))
        d_rmse = float(np.mean([rmse(r["d_hat"], world.D_TRUE) for r in runs]))
        fallback = float(np.mean([r["fallback_events"] for r in runs]))
        frac_m_ge_2 = float(np.mean([r["frac_M_ge_2"] for r in runs]))
        cost_rows.append([variant, sat_mean, sat_se, sat_ci95, energy_overhead, d_rmse, fallback, frac_m_ge_2])
    cost_headers = ["X_variant", "Y_final_SAT", "Y_final_SAT_error", "Y_final_SAT_ci95",
                     "Y_energy_overhead", "Y_d_rmse_final", "Y_fallback_events", "Y_frac_M_ge_2"]
    write_csv("forwarding/2026_1learning_exploration_cost.csv", cost_headers, cost_rows)

    none_sat = np.mean([r["SAT"] for r in variant_results["none"]])
    oracle_sat_final = oracle_sat_by_t[base_cfg.T_SLOTS]
    gap = oracle_sat_final - none_sat
    print(f"\n--explore none final SAT={none_sat:.4f} vs oracle={oracle_sat_final:.4f} (gap={gap:.4f})")
    print("--explore none shows a persistent, non-recovering shortfall -- incomplete learning confirmed."
          if gap >= 0.02 else "--explore none did NOT fail meaningfully here -- reported plainly, not forced.")

    identify_frac = np.mean([r["frac_M_ge_2"] for r in variant_results["identify"]])
    epsilon_frac = np.mean([r["frac_M_ge_2"] for r in variant_results["epsilon"]])
    print(f"frac ranks reaching M>=2: epsilon={epsilon_frac:.3f} identify={identify_frac:.3f}")
    if epsilon_frac < 0.7:
        print("epsilon does NOT lift most of the catalogue over M>=2 -- identify variant's cost is the relevant finding.")


if __name__ == "__main__":
    main()
