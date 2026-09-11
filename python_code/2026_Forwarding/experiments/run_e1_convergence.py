"""E1 -- Estimator convergence: RMSE of each estimator vs. ground truth, versus
observation count (log-spaced 10 to 1e5), against the analytical predicted sd
from Part 1's corollaries. Each estimator is tested in isolation (the other two
held at their true values) so the comparison targets one estimator's own
convergence rate, matching how Part 1 states each estimator's sd formula
independently.

d_hat isolation note: "observations" for d_hat is R periods; each period spends
a fixed M=D_HAT_M probes (chosen to keep q=1-(1-n)^M comfortably above the
noisy-estimate floor across the whole N_LINK range at the forwarding suite's
operating point) so the closed-form sd(d_hat) formula (which assumes fixed M)
applies exactly. n_hat is fed to this test as ground truth, isolating d_hat's
own convergence.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.estimators import estimate_n_hat
from preface.metrics import error_pair, rmse
from preface.world import make_world

from .common import write_csv

N_SEEDS = 30
D_HAT_M = 3


def logspace_int(lo: int, hi: int, num: int) -> list[int]:
    vals = np.unique(np.round(np.logspace(np.log10(lo), np.log10(hi), num)).astype(int))
    return vals.tolist()


def main():
    cfg = forwarding_suite()
    world = make_world(cfg, np.random.default_rng(0))
    X = logspace_int(10, 100_000, 25)

    q_fixed = 1 - (1 - world.N_LINK) ** D_HAT_M
    assert q_fixed.min() > cfg.Q_HAT_FLOOR, "D_HAT_M too small for this N_LINK range -- raise it"

    rows = []
    for X_obs in X:
        # --- 1.1 n_hat: m = X_obs configuration-phase probes per producer ---
        n_rmses = [rmse(*_n_hat_trial(world, X_obs, seed)) for seed in range(N_SEEDS)]
        n_rmse_mean = np.mean(n_rmses)
        n_rmse_se, n_rmse_ci95 = error_pair(np.std(n_rmses), N_SEEDS)
        n_predicted = np.sqrt(np.mean(world.N_LINK * (1 - world.N_LINK) / X_obs))

        # --- 1.2 d_hat: R = X_obs periods, fixed M, perfect n_hat (isolates d_hat) ---
        d_rmses = [rmse(*_d_hat_trial(cfg, world, X_obs, q_fixed, seed)) for seed in range(N_SEEDS)]
        d_rmse_mean = np.mean(d_rmses)
        d_rmse_se, d_rmse_ci95 = error_pair(np.std(d_rmses), N_SEEDS)
        pred_sd_i = np.sqrt(world.D_TRUE * q_fixed * (1 - world.D_TRUE * q_fixed)) / (q_fixed * np.sqrt(X_obs))
        d_predicted = np.sqrt(np.mean(pred_sd_i ** 2))

        # --- 1.3 rho_hat: T = X_obs slots, growing window, correct counting ---
        rho_rmses = [rmse(*_rho_hat_trial(cfg, world, X_obs, seed)) for seed in range(N_SEEDS)]
        rho_rmse_mean = np.mean(rho_rmses)
        rho_rmse_se, rho_rmse_ci95 = error_pair(np.std(rho_rmses), N_SEEDS)
        rho_predicted = np.sqrt(np.mean(world.RHO * (1 - cfg.GAMMA * world.p_pop) / X_obs))

        rows.append([
            X_obs, n_rmse_mean, n_rmse_se, n_rmse_ci95, d_rmse_mean, d_rmse_se, d_rmse_ci95,
            rho_rmse_mean, rho_rmse_se, rho_rmse_ci95, n_predicted, d_predicted, rho_predicted,
        ])
        print(f"X_observations={X_obs:>7d}  n_rmse={n_rmse_mean:.5f} (pred {n_predicted:.5f})  "
              f"d_rmse={d_rmse_mean:.5f} (pred {d_predicted:.5f})  "
              f"rho_rmse={rho_rmse_mean:.5f} (pred {rho_predicted:.5f})")

    headers = ["X_observations",
               "Y_n_rmse", "Y_n_rmse_error", "Y_n_rmse_ci95",
               "Y_d_rmse", "Y_d_rmse_error", "Y_d_rmse_ci95",
               "Y_rho_rmse", "Y_rho_rmse_error", "Y_rho_rmse_ci95",
               "Y_n_predicted", "Y_d_predicted", "Y_rho_predicted"]
    write_csv("forwarding/2026_1learning_convergence.csv", headers, rows)


def _n_hat_trial(world, m, seed):
    rng = np.random.default_rng(1_000_000 + seed)
    n_hat, _ = estimate_n_hat(world.N_LINK, m, rng)
    return n_hat, world.N_LINK


def _d_hat_trial(cfg, world, R, q_fixed, seed):
    rng = np.random.default_rng(2_000_000 + seed)
    hidden = rng.random((R, cfg.N)) < world.D_TRUE[None, :]
    probe_hits = rng.random((R, cfg.N, D_HAT_M)) < world.N_LINK[None, :, None]
    Z = hidden & probe_hits.any(axis=2)
    d_hat = np.clip(Z.mean(axis=0) / q_fixed, 0.0, 1.0)
    return d_hat, world.D_TRUE


def _rho_hat_trial(cfg, world, T, seed):
    rng = np.random.default_rng(3_000_000 + seed)
    arrivals = rng.binomial(cfg.C, cfg.GAMMA * world.p_pop, size=(T, cfg.N))
    rho_hat = arrivals.mean(axis=0)
    return rho_hat, world.RHO


if __name__ == "__main__":
    main()
