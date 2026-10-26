"""Recompute the Y_*_analytical columns of data/*.csv under the one-transmission-per-minislot
model, at the lambdas the ndnSIM campaign actually ran.

The closed forms of Section V (preface/analytical.py::analytical_prediction_period) are a
deterministic function of (config, world, lambda). The configuration is the forwarding suite
with B = 1 probe per minislot; the world is the shared master pool sliced to N, which is the
population --worldSeed=1 reproduces; lambda is whatever the matching ndnSIM row used:

  energy     lambda.json["energy:<E*>:<arm>"]   (bisected to the target E*)
  cache      lambda.json["cache:<C_H>:<arm>"]
  producers, skew, gamma   harness.LAM_FIXED  (the nominal calibration)

Only Y_proposed_analytical and Y_fresh_analytical are written. The *_analytical_episode columns
are the older episode-renewal model at B = 5 and are left as they were; nothing plots them.
Run after make_paper_csvs.py.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PY = REPO / "python_code" / "2026_Forwarding"
sys.path.insert(0, str(PY))

from preface.analytical import analytical_prediction_period   # noqa: E402
from preface.config import forwarding_suite                     # noqa: E402
from experiments.common import sliced_world                     # noqa: E402

from harness import LAM_FIXED, OUT                              # noqa: E402

DATA = PY / "data"
METRIC_KEY = {"SAT": 0, "RToF": 1, "HR": 2}
# axis -> (config field, X column, lambda source)
AXES = {
    "energy": (None, "X_energy_budget", "energy"),
    "cache": ("C_H", "X_cache_capacity", "cache"),
    "producers": ("N", "X_num_producers", None),
    "skew": ("S", "X_zipf_skew", None),
    "gamma": ("GAMMA", "X_request_rate", None),
}


def main():
    lam_table = json.loads((OUT / "lambda.json").read_text())
    base = forwarding_suite(B=1.0)     # one transmission per minislot
    assert base.PROBE_BUDGET == 1
    for axis, (field, xcol, source) in AXES.items():
        for metric in ("SAT", "HR", "RToF"):
            path = DATA / f"2026_1forwarding_{metric}_{axis}.csv"
            if not path.exists():
                continue
            df = pd.read_csv(path)
            if "Y_proposed_analytical" not in df.columns:
                continue
            out = {"proposed": [], "fresh": []}
            for _, r in df.iterrows():
                v = r[xcol]
                cfg = base if field is None else base.with_(
                    **{field: int(v) if field in ("N", "C_H") else float(v)})
                world = sliced_world(cfg)
                for arm in ("proposed", "fresh"):
                    if source is None:
                        lam = LAM_FIXED[arm]
                    else:
                        key = f"{source}:{v:g}:{arm}" if source == "cache" else f"{source}:{v}:{arm}"
                        lam = lam_table[key]
                    pred = analytical_prediction_period(cfg, world, arm == "proposed", lam)
                    out[arm].append(pred[METRIC_KEY[metric]])
            df["Y_proposed_analytical"] = out["proposed"]
            df["Y_fresh_analytical"] = out["fresh"]
            df.to_csv(path, index=False)
            sim = df["Y_proposed"].to_numpy()
            mare = (abs(df["Y_proposed_analytical"].to_numpy() - sim) / sim).mean()
            print(f"{axis:<10} {metric:<5} rows={len(df)}  proposed MARE={100 * mare:5.1f}%")


if __name__ == "__main__":
    main()
