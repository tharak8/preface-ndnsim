"""E5 -- Full comparison against state of the art: regenerate every existing
forwarding sweep (energy, gamma, producers, skew, cache) with the learning
policy added as a fourth series, keeping oracle-PreFACE ("proposed") for
reference. Written to results_learning_v2/ (a new directory -- neither the
original results/ tree nor the pre-audit results_learning/ tree is touched).
The comprehensive before/after diff across ALL policy columns (not just
Y_proposed) is built separately by build_diff_report.py once every experiment
has been regenerated.

Sweep protocol matches MACLaRN_forwarding.ipynb cells 44-58 exactly:
  - LAM for proposed/FRESH/learned is calibrated *once*, at the baseline
    scenario, then held fixed across every sweep point.
  - Producers are sliced from a shared master pool (experiments.common.
    sliced_world) so growing N only adds producers rather than resampling
    everyone.
  - The analytical overlay (Prop. 2, "Pass 3", preface.analytical) is ported
    verbatim from the notebook; the learned series has no analytical
    counterpart and is reported empirically only. compute_M is a pure
    function of the belief-recursion threshold rule and is NOT affected by
    Change 1 (the period-held-state physics fix) -- only the simulated
    numbers it's compared against move.
  - The learned series uses --explore epsilon (N_D_ESTIMATOR defaults to
    "postsuccess", Change 2's recommended primary route).

Change 1 (root-defect fix) moves every simulated number here -- most visibly
FRESH, whose stopping rule benefits directly from within-period persistence.
See FINDINGS.md for the before/after diff.
"""
from __future__ import annotations

import numpy as np

from preface.analytical import analytical_prediction_corrected
from preface.config import forwarding_suite
from preface.engine import FRESH, LA, LEARNED, ORACLE, calibrate_lambda, run_simulation

from .common import N_SEEDS_DEFAULT, series_dual, sliced_world, write_csv

N_SEEDS = N_SEEDS_DEFAULT
BASELINE_TARGET_ENERGY = 2.0

SWEEP_AXES = {
    "energy": ("B", [1, 2, 3, 4, 5, 7, 10], "energy_budget"),
    "gamma": ("GAMMA", [0.01, 0.02, 0.03, 0.05, 0.08, 0.12, 0.18], "request_rate"),
    "producers": ("N", [10, 20, 30, 40, 50, 60, 70, 80, 90, 100], "num_producers"),
    "skew": ("S", [0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.5], "zipf_skew"),
    "cache": ("C_H", [1, 2, 5, 10, 15, 20, 30, 50], "cache_capacity"),
}
METRICS = [("SAT", "SAT"), ("HR", "HR"), ("J_norm", "RToF")]


def run_policy_sweep(base_cfg, axis_field, values, lam_oracle, lam_fresh, lam_learned):
    out = {name: {"SAT": [], "HR": [], "J_norm": [],
                   "SAT_se": [], "HR_se": [], "J_norm_se": [],
                   "SAT_ci95": [], "HR_ci95": [], "J_norm_ci95": []}
           for name in ("proposed", "fresh", "la", "learned")}
    ana = {name: {"SAT": [], "HR": [], "J_norm": []} for name in ("proposed", "fresh")}

    for v in values:
        cfg_v = base_cfg.with_(**{axis_field: v})
        world = sliced_world(cfg_v)

        policy_cfgs = {
            "proposed": (cfg_v.with_(LAM=lam_oracle), ORACLE),
            "fresh": (cfg_v.with_(LAM=lam_fresh), FRESH),
            "la": (cfg_v, LA),
            "learned": (cfg_v.with_(LAM=lam_learned, EXPLORE="epsilon"), LEARNED),
        }
        for name, (cfg_p, spec) in policy_cfgs.items():
            runs = [run_simulation(cfg_p, world, spec, seed=s) for s in range(N_SEEDS)]
            for key in ("SAT", "HR", "J_norm"):
                mean, se, ci95 = series_dual(runs, key)
                out[name][key].append(mean)
                out[name][key + "_se"].append(se)
                out[name][key + "_ci95"].append(ci95)

        for name, use_rho in (("proposed", True), ("fresh", False)):
            lam = lam_oracle if name == "proposed" else lam_fresh
            sat, j_norm, hr = analytical_prediction_corrected(cfg_v, world, use_rho, lam)
            ana[name]["SAT"].append(sat)
            ana[name]["HR"].append(hr)
            ana[name]["J_norm"].append(j_norm)

        print(f"  {axis_field}={v} done")

    return out, ana


def main():
    base_cfg = forwarding_suite()
    world_base = sliced_world(base_cfg)

    lam_oracle = calibrate_lambda(base_cfg, world_base, ORACLE, BASELINE_TARGET_ENERGY, seed=0)
    lam_fresh = calibrate_lambda(base_cfg, world_base, FRESH, BASELINE_TARGET_ENERGY, seed=0)
    lam_learned = calibrate_lambda(base_cfg.with_(EXPLORE="epsilon"), world_base, LEARNED, BASELINE_TARGET_ENERGY, seed=0)
    print(f"baseline LAM: proposed={lam_oracle:.4f} fresh={lam_fresh:.4f} learned={lam_learned:.4f}")

    for tag, (field, values, xname) in SWEEP_AXES.items():
        print(f"sweep: {tag} ({field})")
        out, ana = run_policy_sweep(base_cfg, field, values, lam_oracle, lam_fresh, lam_learned)

        for metric_key, metric_name in METRICS:
            headers = [f"X_{xname}"]
            for name in ("proposed", "fresh", "la"):
                headers += [f"Y_{name}", f"Y_{name}_error", f"Y_{name}_ci95"]
            headers += ["Y_proposed_analytical", "Y_fresh_analytical"]
            headers += ["Y_learned", "Y_learned_error", "Y_learned_ci95"]

            rows = []
            for i, x in enumerate(values):
                row = [x]
                for name in ("proposed", "fresh", "la"):
                    row += [out[name][metric_key][i], out[name][metric_key + "_se"][i], out[name][metric_key + "_ci95"][i]]
                row += [ana["proposed"][metric_key][i], ana["fresh"][metric_key][i]]
                row += [out["learned"][metric_key][i], out["learned"][metric_key + "_se"][i], out["learned"][metric_key + "_ci95"][i]]
                rows.append(row)
            csv_name = f"2026_1forwarding_{metric_name}_{tag}.csv"
            write_csv(f"forwarding/{csv_name}", headers, rows)


if __name__ == "__main__":
    main()
