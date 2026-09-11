"""R8 -- CALU against LU as link-quality dispersion varies, at fixed mean.

R5's link sweep holds n_i constant across producers, which makes CALU
identical to LU by construction (a common factor n^{-alpha} cannot reorder
anything) -- it tests Remark 4's second condition and not its first. This
sweeps the dispersion of n_i at a fixed mean of 0.725, the forwarding suite's
own mean, so the first condition is the one varying:

    n_i ~ Uniform(mean - w/2, mean + w/2),  w = 0 ... 1.4

Both rules are calibrated to the same realised energy at every width.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import ORACLE
from preface.world import World, make_world

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many

N_SEEDS = 10
TARGET_ENERGY = 2.0
MEAN_N = 0.725
WIDTHS = [0.0, 0.2, 0.45, 0.7, 0.95, 1.2, 1.4]
RULES = ["lu", "calu"]


def dispersed_world(cfg, world, width, seed=7):
    rng = np.random.default_rng(seed)
    lo, hi = MEAN_N - width / 2, MEAN_N + width / 2
    n = np.clip(rng.uniform(lo, hi, cfg.N), 0.01, 0.99) if width > 0 else np.full(cfg.N, MEAN_N)
    return World(D_TRUE=world.D_TRUE, N_LINK=n, p_pop=world.p_pop, RHO=world.RHO,
                 OFFSET=world.OFFSET, PERIOD_ON=world.PERIOD_ON)


def main():
    cfg = forwarding_suite()
    world = make_world(cfg, np.random.default_rng(0))

    headers = ["X_width", "X_ratio_max_min"]
    for rule in RULES:
        headers += [f"Y_{rule}_HR", f"Y_{rule}_HR_error", f"Y_{rule}_HR_ci95",
                    f"Y_{rule}_SAT", f"Y_{rule}_SAT_error", f"Y_{rule}_SAT_ci95"]
    rows = []
    for w in WIDTHS:
        wd = dispersed_world(cfg, world, w)
        ratio = float(wd.N_LINK.max() / wd.N_LINK.min())
        row = [w, ratio]
        res = {}
        for rule in RULES:
            cfg_r = cfg.with_(RETENTION=rule)
            lam = calibrate_parallel(cfg_r, wd, ORACLE, TARGET_ENERGY)
            runs = run_many([(cfg_r.with_(LAM=lam), wd, ORACLE, s) for s in range(N_SEEDS)])
            hr, sat = agg([r["HR"] for r in runs]), agg([r["SAT"] for r in runs])
            res[rule] = (hr, sat)
            row += list(hr) + list(sat)
        rows.append(row)
        d = res["calu"][0][0] - res["lu"][0][0]
        ce = float(np.hypot(res["calu"][0][1], res["lu"][0][1]))
        print(f"width={w:4.2f} (max/min={ratio:5.2f}x)  LU HR={res['lu'][0][0]:.4f}  "
              f"CALU HR={res['calu'][0][0]:.4f}  diff={d:+.4f} ({d/ce:+.1f} sigma)", flush=True)
    write_csv("forwarding/2026_1forwarding_retention_dispersion.csv", headers, rows)


if __name__ == "__main__":
    main()
