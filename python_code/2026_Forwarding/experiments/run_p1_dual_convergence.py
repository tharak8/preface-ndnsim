"""P1 -- Dual update convergence. LAM is a fixed constant everywhere in both
notebooks (PreFACE_forwarding.ipynb cell 2: "LAM = 2.0 # Lagrange shadow
price (fixed here; no dual update)" -- the comment is the TODO this
experiment closes). Exercises the projected dual ascent Algorithm 2 specifies
instead of the bisection search (`calibrate_lambda`) used for calibration
elsewhere in this codebase: bisection finds the same fixed point but isn't
the iterative update the paper claims. Run on the forwarding suite (matches
the file-naming convention -- "2026_1forwarding_*" -- and the notebook cell
that explicitly flags this as unexercised).

Dual ascent: for a target energy/slot budget B, lambda is updated by
projected subgradient ascent on the Lagrangian dual
  lambda_{k+1} = [lambda_k + step_k * (energy(lambda_k) - B)]_+
with a diminishing step size (step_k = step0/sqrt(k+1)) for convergence.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import ORACLE, calibrate_lambda, run_simulation
from preface.world import make_world

from .common import write_csv

BUDGETS = [1.0, 2.0, 3.5]
ITERS = 30
STEP0 = 2.0
LAM0 = 0.5


def dual_ascent(cfg, world, policy, target_energy, seed=0):
    lam = LAM0
    trace = []
    for k in range(ITERS):
        cfg_k = cfg.with_(LAM=lam)
        e = run_simulation(cfg_k, world, policy, seed=seed)["mean_energy"]
        trace.append((k, lam, e))
        step = STEP0 / np.sqrt(k + 1)
        lam = max(0.0, lam + step * (e - target_energy))
    return trace


def main():
    cfg = forwarding_suite()
    world = make_world(cfg, np.random.default_rng(0))

    rows = []
    for budget in BUDGETS:
        trace = dual_ascent(cfg, world, ORACLE, budget, seed=0)
        for k, lam, e in trace:
            rows.append([k, lam, e, budget])
        final_lam, final_e = trace[-1][1], trace[-1][2]
        print(f"budget={budget}: converged lambda={final_lam:.4f} energy={final_e:.4f}")
    write_csv("forwarding/2026_1forwarding_dual_convergence.csv",
              ["X_iteration", "Y_lambda", "Y_energy", "Y_budget"], rows)

    # lambda*(B) vs. dJ*/dB, via bisection calibration (more precise than the
    # fixed-iteration dual-ascent trace) across a finer budget grid.
    #
    # J* must be measured *per request* (J_norm = J/issued, the same
    # normalization SAT/HR/RToF use throughout this codebase), not as a raw
    # per-slot rate (J/T_SLOTS): the per-episode marginal condition the
    # threshold rule enforces (probe iff rho_c*belief*n*remaining >=
    # lambda*C_ENERGY) is a per-request marginal utility, so lambda's natural
    # units match dJ_norm/dB, not d(system-wide J rate)/dB -- using the raw
    # rate gives a ~30x scale mismatch that looks like a theory violation but
    # is actually just the wrong normalization (checked empirically before
    # settling on J_norm: raw-rate max gap ~54, J_norm max gap ~1.8 with
    # mean(dJ_norm/dB / lambda*) ~= 1.07).
    B_grid = np.array([0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5])
    N_SEEDS_P1 = 10
    lambda_star = []
    J_star = []
    for B in B_grid:
        lam = calibrate_lambda(cfg, world, ORACLE, float(B), seed=0)
        runs = [run_simulation(cfg.with_(LAM=lam), world, ORACLE, seed=s) for s in range(N_SEEDS_P1)]
        j_norm = np.mean([r["J_norm"] for r in runs])  # per-request freshness delivered, at this budget's lambda*
        lambda_star.append(lam)
        J_star.append(j_norm)
        print(f"B={B}: lambda*={lam:.4f} J*(norm)={j_norm:.4f}")

    lambda_star = np.array(lambda_star)
    J_star = np.array(J_star)
    dJ_dB = np.full(len(B_grid), np.nan)
    dJ_dB[1:-1] = (J_star[2:] - J_star[:-2]) / (B_grid[2:] - B_grid[:-2])  # central difference
    dJ_dB[0] = (J_star[1] - J_star[0]) / (B_grid[1] - B_grid[0])          # forward difference at the edges
    dJ_dB[-1] = (J_star[-1] - J_star[-2]) / (B_grid[-1] - B_grid[-2])     # backward difference

    rows2 = [[float(B_grid[i]), float(lambda_star[i]), float(dJ_dB[i])] for i in range(len(B_grid))]
    write_csv("forwarding/2026_1forwarding_lambda_vs_budget.csv",
              ["X_budget", "Y_lambda_star", "Y_dJ_dB"], rows2)

    max_gap = np.nanmax(np.abs(lambda_star - dJ_dB))
    print(f"max |lambda* - dJ*/dB| = {max_gap:.4f}")


if __name__ == "__main__":
    main()
