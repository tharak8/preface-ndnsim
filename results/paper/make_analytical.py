"""Recompute the Y_*_analytical columns of data/*.csv under the one-transmission-per-minislot
model, at the lambdas the ndnSIM campaign actually ran.

The analysis (preface/analytical.py::analytical_prediction_random, Theorem 1 and the
proposition on realized performance) is a deterministic function of (config, world, lambda).
The configuration is the forwarding suite with B = 1 probe per minislot and the sweep point's
parameter. The world is the population ndnSIM itself runs at that point: D_TRUE, N_LINK and the
phase are read from the header of a two-slot --probeLogFile run with the point's own flags,
because ndnSIM draws them from the ns-3 RNG under --worldSeed and they are not the Python
master pool behind experiments.common.sliced_world (only RHO coincides; checked 2026-10-28).
Lambda is the matching ndnSIM row's: lambda.json["<figure>:<X>:<arm>"], every sweep being
energy-matched since the publication-clock campaign.

Only Y_proposed_analytical and Y_fresh_analytical are written. The *_analytical_episode columns
are the older episode-renewal model at B = 5 and are left as they were; nothing plots them.
Run after make_paper_csvs.py.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PY = REPO / "python_code" / "2026_Forwarding"
sys.path.insert(0, str(PY))
sys.path.insert(0, str(PY / "analysis_random_arrivals"))

from preface.analytical import analytical_prediction_random   # noqa: E402
from preface.config import forwarding_suite                     # noqa: E402
from ndnsim_world import world_from_probe_log                   # noqa: E402

from harness import OUT, binary, flags_for                      # noqa: E402
from spec import FIGURES                                        # noqa: E402

DATA = PY / "data"
METRIC_KEY = {"SAT": 0, "RToF": 1, "HR": 2}
# axis -> (config field, X column, the run_grid figure its rows come from). The axis is the
# data/ file stem: the cache axis is fig:cache's LU half, the retention rule the model assumes.
AXES = {
    "energy": (None, "X_energy_budget", "energy"),
    "cache_matched_lu": ("C_H", "X_cache_capacity", "cache"),
    "producers": ("N", "X_num_producers", "producers"),
    "skew": ("S", "X_zipf_skew", "skew"),
    "gamma": ("GAMMA", "X_request_rate", "gamma"),
}


def spec_x(figure, v):
    """The spec grid value a CSV abscissa stands for, so the lambda key is spelled as
    calibrate.py wrote it (10, not 10.0; 0.0, not 0)."""
    for x in FIGURES[figure]["xs"]:
        if float(x) == float(v):
            return x
    raise KeyError(f"{figure}: X={v} is not on the spec grid")


def ndnsim_world(figure, x, cfg):
    """The population ndnSIM runs at this sweep point (world seed 1)."""
    flags = flags_for("proposed", 1.0, 1, **FIGURES[figure]["overrides"](x))
    with tempfile.TemporaryDirectory() as d:
        log = Path(d) / "h.log"
        flags.update(nSlots=2, probeLogFile=log)
        subprocess.run([str(binary())] + [f"--{k}={v}" for k, v in flags.items()],
                       capture_output=True, check=True)
        return world_from_probe_log(log, cfg)


def main():
    lam_table = json.loads((OUT / "lambda.json").read_text())
    base = forwarding_suite(B=1.0)     # one transmission per minislot
    assert base.PROBE_BUDGET == 1
    preds = {}     # one world dump and one solve per (figure, X, arm), shared by the metrics
    for axis, (field, xcol, figure) in AXES.items():
        for metric in ("SAT", "HR", "RToF"):
            path = DATA / f"2026_1forwarding_{metric}_{axis}.csv"
            if not path.exists():
                continue
            df = pd.read_csv(path)
            out = {"proposed": [], "fresh": []}
            for _, r in df.iterrows():
                v = r[xcol]
                x = spec_x(figure, v)
                cfg = base if field is None else base.with_(
                    **{field: int(v) if field in ("N", "C_H") else float(v)})
                if (figure, x) not in preds:
                    world = ndnsim_world(figure, x, cfg)
                    preds[figure, x] = {
                        arm: analytical_prediction_random(
                            cfg, world, arm == "proposed", lam_table[f"{figure}:{x}:{arm}"])
                        for arm in ("proposed", "fresh")}
                for arm in ("proposed", "fresh"):
                    out[arm].append(preds[figure, x][arm][METRIC_KEY[metric]])
            df["Y_proposed_analytical"] = out["proposed"]
            df["Y_fresh_analytical"] = out["fresh"]
            df.to_csv(path, index=False)
            sim = df["Y_proposed"].to_numpy()
            mare = (abs(df["Y_proposed_analytical"].to_numpy() - sim) / sim).mean()
            print(f"{axis:<10} {metric:<5} rows={len(df)}  proposed MARE={100 * mare:5.1f}%")


if __name__ == "__main__":
    main()
