"""R29 -- operating curves for the forwarding comparison, emitted for plotting.

Both PreFACE and BestRoute trade energy for service through one knob, so the
honest picture is not two points but two curves in the (realised energy,
service) plane. This emits them, plus the deployed strategies as isolated
points to be marked on the same axes.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import LA, NFD, ORACLE
from preface.world import make_world

from .common import write_csv
from .common_rev import agg, run_many

N_SEEDS = 10
METRICS = ["mean_energy", "SAT", "HR", "J_norm"]
LAMBDAS = [0.3, 0.5, 0.8, 1.0, 1.3, 1.6, 2.0, 2.5, 3.2, 4.0, 5.5]
INTERVALS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 24, 28, 32, 36, 40]
HDR = ["X_energy", "Y_SAT", "Y_SAT_error", "Y_HR", "Y_HR_error", "Y_J", "Y_J_error"]


def series(cfg, world, pol):
    runs = run_many([(cfg, world, pol, s) for s in range(N_SEEDS)])
    return {m: agg([r[m] for r in runs]) for m in METRICS}


def row(st):
    return [f"{st['mean_energy'][0]:.17g}"] + [f"{x:.17g}" for m in ("SAT", "HR", "J_norm")
                                               for x in (st[m][0], st[m][1])]


def main():
    cfg0 = forwarding_suite()
    world = make_world(cfg0, np.random.default_rng(0))

    pa = [series(cfg0.with_(LAM=l), world, ORACLE) for l in LAMBDAS]
    write_csv("forwarding/2026_1forwarding_curve_preface.csv", HDR,
              sorted([row(s) for s in pa], key=lambda r: float(r[0])))

    br = [series(cfg0.with_(RETX_INTERVAL=r), world, NFD) for r in INTERVALS]
    write_csv("forwarding/2026_1forwarding_curve_nfd.csv", HDR,
              sorted([row(s) for s in br], key=lambda r: float(r[0])))

    pts = {"BestRoute default": series(cfg0.with_(RETX_BACKOFF=True, RETX_INTERVAL=1), world, NFD),
           "Multicast/ASF": series(cfg0.with_(RETX_INTERVAL=1), world, NFD),
           "LA": series(cfg0, world, LA)}
    write_csv("forwarding/2026_1forwarding_curve_points.csv", HDR,
              [row(s) for s in pts.values()])
    for n, s in pts.items():
        print(f"{n:<20} energy={s['mean_energy'][0]:.3f} SAT={s['SAT'][0]:.4f} "
              f"HR={s['HR'][0]:.4f} J={s['J_norm'][0]:.2f}", flush=True)


if __name__ == "__main__":
    main()
