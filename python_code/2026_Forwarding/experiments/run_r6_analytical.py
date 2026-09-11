"""R6 (review item 8) -- rebuild every released CSV with the analytical columns
recomputed under the period-renewal model.

No simulation is re-run: Y_*_analytical is a deterministic function of
(config, world, lambda), so the corrected prediction can be dropped into the
existing files. Every CSV in results_learning_v2/forwarding/ is copied to the
output root; the sweep files get:

    Y_proposed_analytical / Y_fresh_analytical  <- period-renewal model (new)
    Y_*_analytical_episode                      <- the previous episode-renewal
                                                   model, retained so the two
                                                   can be compared in one place

and everything else is copied verbatim. The lambda values are the ones E5
calibrated at the baseline and held fixed across each sweep (recorded below);
sliced_world is deterministic, so the worlds reproduce exactly.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd

from preface.analytical import analytical_prediction_corrected, analytical_prediction_period
from preface.config import forwarding_suite

from .common import OUTPUT_ROOT, sliced_world

SRC = Path("results_learning_v2/forwarding")

# E5's baseline calibration, held fixed across every sweep point (see
# run_e5_full_comparison.py and the notebook's recorded output).
LAM_PROPOSED = 1.5930
LAM_FRESH = 12.2131

AXES = {
    "energy": ("B", "X_energy_budget"),
    "gamma": ("GAMMA", "X_request_rate"),
    "producers": ("N", "X_num_producers"),
    "skew": ("S", "X_zipf_skew"),
    "cache": ("C_H", "X_cache_capacity"),
    "producers_fixedratio": ("N", "X_num_producers"),
}
METRIC_KEY = {"SAT": 0, "RToF": 1, "HR": 2}


def main():
    dst = OUTPUT_ROOT / "forwarding"
    dst.mkdir(parents=True, exist_ok=True)

    for src_file in sorted(SRC.glob("*")):
        if src_file.suffix != ".csv":
            continue
        shutil.copy(src_file, dst / src_file.name)

    base = forwarding_suite()
    report = []
    for axis, (field, xcol) in AXES.items():
        for metric in ("SAT", "HR", "RToF"):
            path = dst / f"2026_1forwarding_{metric}_{axis}.csv"
            if not path.exists():
                continue
            df = pd.read_csv(path)
            if "Y_proposed_analytical" not in df.columns:
                continue
            df["Y_proposed_analytical_episode"] = df["Y_proposed_analytical"]
            df["Y_fresh_analytical_episode"] = df["Y_fresh_analytical"]

            new_p, new_f = [], []
            for _, r in df.iterrows():
                v = r[xcol]
                over = {field: int(v) if field in ("N", "C_H") else float(v)}
                cfg_v = base.with_(**over)
                if axis == "producers_fixedratio":
                    cfg_v = cfg_v.with_(C_H=max(1, int(round(0.2 * cfg_v.N))))
                world = sliced_world(cfg_v)
                new_p.append(analytical_prediction_period(cfg_v, world, True, LAM_PROPOSED)[METRIC_KEY[metric]])
                new_f.append(analytical_prediction_period(cfg_v, world, False, LAM_FRESH)[METRIC_KEY[metric]])
            df["Y_proposed_analytical"] = new_p
            df["Y_fresh_analytical"] = new_f
            df.to_csv(path, index=False)

            sim = df["Y_proposed"].to_numpy()
            e_old = (df["Y_proposed_analytical_episode"].to_numpy() - sim) / sim
            e_new = (df["Y_proposed_analytical"].to_numpy() - sim) / sim
            report.append((axis, metric, abs(e_old).mean(), abs(e_new).mean()))
            print(f"{axis:<20} {metric:<5} MARE episode={100*abs(e_old).mean():6.1f}%  "
                  f"period={100*abs(e_new).mean():6.1f}%", flush=True)

    old = sum(r[2] for r in report) / len(report)
    new = sum(r[3] for r in report) / len(report)
    print(f"\nOVERALL (proposed, unweighted over sweep/metric pairs): "
          f"episode={100*old:.1f}%  period={100*new:.1f}%", flush=True)


if __name__ == "__main__":
    main()
