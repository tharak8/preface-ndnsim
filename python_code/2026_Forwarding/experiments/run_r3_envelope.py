"""R3 (review items 11-13) -- the envelope identity, done properly.

Three things at once:

  (11) NORMALISATION. lambda prices one probe against the one-time freshness
       gain rho_c * belief * n * remaining, and rho_c is a per-slot arrival
       rate, so the objective lambda is the derivative of is the *per-slot* J
       rate. J_norm (per issued request) differs from it by exactly
       sum_c rho_c = C*gamma. The earlier pass compared lambda* against
       dJ_norm/dB, i.e. off by that factor. Both are reported here.

  (13) GRID. Finite differences on a 0.5-wide grid are coarse; this uses 0.25
       and reports a Richardson-extrapolated derivative as well.

  (12) DUALITY GAP. The relaxation prices energy only. Algorithm 1 additionally
       enforces a hard cap of PROBE_BUDGET probes per slot, and the index it
       maximises is myopic -- it credits a probe with serving the consumers
       waiting *now*, and not with seeding a cache entry that serves the rest of
       the period for free. Both push the true marginal value of energy above
       the price at which the rule stops probing. To separate them, the sweep is
       repeated with the per-slot cap lifted (PROBE_BUDGET large) and with the
       cache disabled (C_H=0), so each candidate explanation can be switched off.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import ORACLE, run_simulation
from preface.world import make_world

from .common import write_csv
from .common_rev import N_WORKERS, calibrate_parallel

from concurrent.futures import ProcessPoolExecutor

B_GRID = np.arange(0.5, 4.51, 0.25)
N_SEEDS = 10
CALIB_ITERS = 16


def _j(args):
    cfg, world, lam, seed = args
    return run_simulation(cfg.with_(LAM=lam), world, ORACLE, seed=seed)["J_norm"]


def _sweep(cfg, world, tag):
    lam_star = []
    for B in B_GRID:
        lam_star.append(calibrate_parallel(cfg, world, ORACLE, float(B), iters=CALIB_ITERS))
    tasks = [(cfg, world, lam_star[i], s) for i in range(len(B_GRID)) for s in range(N_SEEDS)]
    with ProcessPoolExecutor(max_workers=N_WORKERS) as ex:
        js = list(ex.map(_j, tasks, chunksize=1))
    J = np.array(js).reshape(len(B_GRID), N_SEEDS).mean(axis=1)

    lam_star = np.array(lam_star)
    h = B_GRID[1] - B_GRID[0]
    dJ = np.full(len(B_GRID), np.nan)
    dJ[1:-1] = (J[2:] - J[:-2]) / (2 * h)
    dJ[0] = (J[1] - J[0]) / h
    dJ[-1] = (J[-1] - J[-2]) / h
    # Richardson: central difference at h and 2h -> O(h^4)
    dJ_rich = dJ.copy()
    dJ_rich[2:-2] = (4 * (J[3:-1] - J[1:-3]) / (2 * h) - (J[4:] - J[:-4]) / (4 * h)) / 3

    rho_sum = cfg.C * cfg.GAMMA           # sum_c rho_c
    dJ_slot = dJ * rho_sum                # per-slot J rate, the units lambda is in
    dJ_slot_rich = dJ_rich * rho_sum

    print(f"\n=== {tag} (sum rho = {rho_sum:g}) ===", flush=True)
    print("   B  lambda*   dJ_norm/dB  dJ_slot/dB  ratio_norm  ratio_slot", flush=True)
    for i, B in enumerate(B_GRID):
        print(f"{B:5.2f} {lam_star[i]:8.4f} {dJ[i]:11.4f} {dJ_slot[i]:11.4f} "
              f"{dJ[i]/lam_star[i]:11.3f} {dJ_slot[i]/lam_star[i]:11.3f}", flush=True)
    interior = slice(1, -1)
    print(f"mean ratio (per-request norm.) = {np.mean(dJ[interior]/lam_star[interior]):.3f}", flush=True)
    print(f"mean ratio (per-slot norm.)    = {np.mean(dJ_slot[interior]/lam_star[interior]):.3f}", flush=True)
    print(f"mean ratio (per-slot, Richardson) = "
          f"{np.nanmean(dJ_slot_rich[2:-2]/lam_star[2:-2]):.3f}", flush=True)
    return lam_star, J, dJ, dJ_slot, dJ_slot_rich


def main():
    cfg = forwarding_suite()
    world = make_world(cfg, np.random.default_rng(0))

    lam_star, J, dJ, dJ_slot, dJ_rich = _sweep(cfg, world, "nominal (cap 5/slot, cache K=10)")
    headers = ["X_budget", "Y_lambda_star", "Y_dJ_dB", "Y_dJ_dB_perslot",
               "Y_dJ_dB_perslot_richardson", "Y_J_star"]
    rows = [[float(B_GRID[i]), float(lam_star[i]), float(dJ[i]), float(dJ_slot[i]),
             float(dJ_rich[i]), float(J[i])] for i in range(len(B_GRID))]
    write_csv("forwarding/2026_1forwarding_lambda_vs_budget_fine.csv", headers, rows)

    # (12) switch off each candidate explanation in turn.
    _sweep(cfg.with_(B=50.0), world, "per-slot probe cap lifted (B=50 -> cap 50/slot)")
    _sweep(cfg.with_(C_H=0), world, "cache disabled (K=0)")


if __name__ == "__main__":
    main()
