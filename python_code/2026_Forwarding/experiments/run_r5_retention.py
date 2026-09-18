"""R5 (review items 7 and 9, plus one finding of our own) -- retention rules
under the corrected simulator, at the forwarding suite's parameters.

Finding first, because it changes how Section IX-I must be read: the forwarding
simulator does not implement Eq. 11 at all. PreFACE_forwarding.ipynb cell 10 is
explicit -- "popularity-freshness retention / Eq. 11; swapped for a plain
recency-based baseline" -- and the port inherited it, so every forwarding-suite
number was produced with LRU retention and unconditional admission while
Algorithm 1 prints the U_c rule. cfg.RETENTION now selects between them.

Two sweeps, both with lambda calibrated per (rule, point) to a common realised
energy so the retention rule is compared at equal cost:

  (a) cache capacity, Table II parameters (n_i in [0.5, 0.95]) -- this is
      review item 7's "regenerate Section X-I under Table III with the corrected
      simulator". If CALU and LU coincide here, that is Remark 4's second
      condition being satisfied while its first fails, and is reported as
      confirmation rather than dropped.
  (b) link quality, holding n_i constant across producers and sweeping it, to
      locate the boundary Remark 4 predicts.

On item 9 (a popularity-aware caching baseline): LU *is* that baseline. The
paper's own Section VII states that the transient-content schemes it cites
correspond to alpha=0, which is LU exactly; a literal port of CFPC is not
attempted here and is flagged in the text instead.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import ORACLE, run_simulation
from preface.world import World, make_world

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many

N_SEEDS = 10
TARGET_ENERGY = 2.0
RULES = ["lru", "lu", "calu", "lfu"]
CACHE_SIZES = [1, 2, 5, 10, 15, 20, 30, 50]
LINK_QUALITIES = [0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 0.95]


def constant_link_world(cfg, world, n_value: float) -> World:
    return World(D_TRUE=world.D_TRUE, N_LINK=np.full(cfg.N, n_value), p_pop=world.p_pop,
                 RHO=world.RHO, OFFSET=world.OFFSET, PERIOD_ON=world.PERIOD_ON)


def _sweep(cfg0, world0, axis_name, values, make_cfg_world, out_name):
    headers = ["X"]
    for rule in RULES:
        headers += [f"Y_{rule}_HR", f"Y_{rule}_HR_error", f"Y_{rule}_HR_ci95",
                    f"Y_{rule}_SAT", f"Y_{rule}_SAT_error", f"Y_{rule}_SAT_ci95",
                    f"Y_{rule}_J", f"Y_{rule}_J_error", f"Y_{rule}_J_ci95",
                    f"Y_{rule}_lambda"]
    rows = []
    for v in values:
        cfg_v, world_v = make_cfg_world(cfg0, world0, v)
        row = [v]
        line = [f"{axis_name}={v}"]
        for rule in RULES:
            cfg_r = cfg_v.with_(RETENTION=rule)
            lam = calibrate_parallel(cfg_r, world_v, ORACLE, TARGET_ENERGY)
            runs = run_many([(cfg_r.with_(LAM=lam), world_v, ORACLE, s) for s in range(N_SEEDS)])
            hr = agg([r["HR"] for r in runs])
            sat = agg([r["SAT"] for r in runs])
            j = agg([r["J_norm"] for r in runs])
            row += list(hr) + list(sat) + list(j) + [lam]
            line.append(f"{rule}: HR={hr[0]:.4f} SAT={sat[0]:.4f}")
        rows.append(row)
        print("  ".join(line), flush=True)
    write_csv(f"forwarding/{out_name}", headers, rows)
    return rows


def main():
    cfg = forwarding_suite()
    world = make_world(cfg, np.random.default_rng(0))

    print("=== (a) cache capacity, forwarding-suite parameters ===", flush=True)
    _sweep(cfg, world, "K", CACHE_SIZES,
           lambda c, w, v: (c.with_(C_H=v), w),
           "2026_1forwarding_retention_cache.csv")

    print("\n=== (b) link quality (n_i constant across producers) ===", flush=True)
    _sweep(cfg, world, "n", LINK_QUALITIES,
           lambda c, w, v: (c, constant_link_world(c, w, v)),
           "2026_1forwarding_retention_link.csv")


if __name__ == "__main__":
    main()
