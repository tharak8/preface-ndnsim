"""P4 -- Producer sweep at fixed cache ratio. The existing producer sweep
(PreFACE_forwarding.ipynb cell 53) holds C_H=10 fixed while N goes 10->100,
so the cache/catalogue ratio falls from 1.0 to 0.1 and N vs. that ratio are
confounded -- any trend could be "more producers" or "relatively less cache".
Re-run with C_H = 0.2*N (constant ratio, matching the baseline's own
C_H/N = 10/50 = 0.2) so N is varied in isolation.

Methodology otherwise identical to the original sweep and to E5: LAM
calibrated once at the standard baseline (N=50, C_H=10) and held fixed
across the sweep; producers sliced from E5's shared master pool so this
sweep's producer identities match E5's producer-count sweep exactly, isolating
the fixed-ratio change as the only methodological difference from the
original (and from E5's confounded-ratio replication of it).
"""
from __future__ import annotations

import numpy as np

from preface.analytical import analytical_prediction_corrected
from preface.config import forwarding_suite
from preface.engine import FRESH, LA, ORACLE, calibrate_lambda, run_simulation
from preface.world import make_world

from .common import N_SEEDS_DEFAULT, series_dual, sliced_world, write_csv

N_SEEDS = N_SEEDS_DEFAULT
BASELINE_TARGET_ENERGY = 2.0
PRODUCER_VALUES = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]


def main():
    base_cfg = forwarding_suite()
    world_base = make_world(base_cfg, np.random.default_rng(0))

    lam_oracle = calibrate_lambda(base_cfg, world_base, ORACLE, BASELINE_TARGET_ENERGY, seed=0)
    lam_fresh = calibrate_lambda(base_cfg, world_base, FRESH, BASELINE_TARGET_ENERGY, seed=0)
    print(f"baseline LAM: proposed={lam_oracle:.4f} fresh={lam_fresh:.4f}")

    out = {name: {"SAT": [], "HR": [], "J_norm": [],
                   "SAT_se": [], "HR_se": [], "J_norm_se": [],
                   "SAT_ci95": [], "HR_ci95": [], "J_norm_ci95": []}
           for name in ("proposed", "fresh", "la")}
    ana = {"proposed": {"SAT": [], "HR": [], "J_norm": []}, "fresh": {"SAT": [], "HR": [], "J_norm": []}}

    for N in PRODUCER_VALUES:
        ch = int(round(0.2 * N))
        cfg_v = base_cfg.with_(N=N, C_H=ch)
        world = sliced_world(cfg_v)

        policy_cfgs = {
            "proposed": (cfg_v.with_(LAM=lam_oracle), ORACLE),
            "fresh": (cfg_v.with_(LAM=lam_fresh), FRESH),
            "la": (cfg_v, LA),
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

        print(f"N={N:>3d} C_H={ch:>3d} (ratio={ch/N:.2f})  "
              f"SAT_proposed={out['proposed']['SAT'][-1]:.4f}  SAT_fresh={out['fresh']['SAT'][-1]:.4f}  "
              f"SAT_la={out['la']['SAT'][-1]:.4f}")

    for metric_key, metric_name in (("SAT", "SAT"), ("HR", "HR"), ("J_norm", "RToF")):
        headers = ["X_num_producers"]
        for name in ("proposed", "fresh", "la"):
            headers += [f"Y_{name}", f"Y_{name}_error", f"Y_{name}_ci95"]
        headers += ["Y_proposed_analytical", "Y_fresh_analytical"]

        rows = []
        for i, n in enumerate(PRODUCER_VALUES):
            row = [n]
            for name in ("proposed", "fresh", "la"):
                row += [out[name][metric_key][i], out[name][metric_key + "_se"][i], out[name][metric_key + "_ci95"][i]]
            row += [ana["proposed"][metric_key][i], ana["fresh"][metric_key][i]]
            rows.append(row)
        write_csv(f"forwarding/2026_1forwarding_{metric_name}_producers_fixedratio.csv", headers, rows)


if __name__ == "__main__":
    main()
