"""R22 -- when does the link-aware exponent actually pay?

Proposition 3 says an energy-constrained forwarding layer truncates the
link-quality spread CALU exists to exploit, so alpha=1 should be inert in the
paper's own regime and should separate only where forwarding does no
filtering. This runs the capacity sweep K=1..20 in both regimes:

  constrained : B=5   (nominal), n_i ~ U[0.5,0.95]  -- 1.9x spread
  slack       : B=50, n_i spanning [0.01,0.8]       -- 80x spread, and a budget
                                                       loose enough that the
                                                       threshold rejects little

Every rule is calibrated to the same realised energy at every capacity within
each regime, so the comparison is matched-energy throughout.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import ORACLE
from preface.world import World, make_world

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many

N_SEEDS = 10
CAPACITIES = [1, 2, 3, 5, 8, 10, 12, 15, 18, 20]
RULES = ["lru", "lfu", "lu", "calu"]


def dispersed(cfg, world, lo=0.01, hi=0.8):
    """Wide, rank-uncorrelated link qualities: the dispersion CALU needs."""
    rng = np.random.default_rng(11)
    return World(D_TRUE=world.D_TRUE, N_LINK=rng.uniform(lo, hi, cfg.N),
                 p_pop=world.p_pop, RHO=world.RHO, OFFSET=world.OFFSET,
                 PERIOD_ON=world.PERIOD_ON)


def sweep(cfg0, world, target_energy, tag):
    headers = ["X_cache_capacity"]
    for r in RULES:
        headers += [f"Y_{r}", f"Y_{r}_error", f"Y_{r}_ci95"]
    rows = []
    for K in CAPACITIES:
        row = [K]
        line = [f"[{tag}] K={K:>2}"]
        hrs = {}
        for rule in RULES:
            cfg = cfg0.with_(C_H=K, RETENTION=rule)
            lam = calibrate_parallel(cfg, world, ORACLE, target_energy)
            runs = run_many([(cfg.with_(LAM=lam), world, ORACLE, s) for s in range(N_SEEDS)])
            hr = agg([r["HR"] for r in runs])
            hrs[rule] = hr
            row += list(hr)
            line.append(f"{rule}={hr[0]:.4f}")
        d = hrs["calu"][0] - hrs["lu"][0]
        ce = float(np.hypot(hrs["calu"][1], hrs["lu"][1]))
        line.append(f"CALU-LU={d:+.4f} ({d/ce:+.1f}s)")
        rows.append(row)
        print("  ".join(line), flush=True)
    write_csv(f"forwarding/2026_1forwarding_retention_{tag}.csv", headers, rows)


def main():
    cfg = forwarding_suite()
    world = make_world(cfg, np.random.default_rng(0))
    print("=== constrained regime (paper's own: B=5, n in [0.5,0.95]) ===", flush=True)
    sweep(cfg, world, 2.0, "constrained")
    print("\n=== slack regime (B=50, n in [0.01,0.8]) ===", flush=True)
    cfg_s = cfg.with_(B=50.0)
    sweep(cfg_s, dispersed(cfg_s, world), 20.0, "slack")


if __name__ == "__main__":
    main()
