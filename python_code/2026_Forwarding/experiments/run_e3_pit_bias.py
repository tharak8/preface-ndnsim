"""E3 -- The PIT counting bias.

Part 1: an isolated, single-slot-PIT-lifetime microbenchmark (matching
tests/test_estimators.py's construction) that validates the closed-form
undercount factor m_c = rho_c / (1-(1-gamma*p_c)^C) to at least three
decimals, using the forwarding suite's actual popularity distribution.

Part 2: end-to-end impact, using the *real* router (not the isolated
microbenchmark): the learned policy's rho_hat is fed by either the correct
(interests_all) or biased (pit_insertions) counter, everything else identical
(same --explore epsilon remedy as E2, since that's the functioning
configuration). LAM is calibrated separately for each of the two counting
variants to the same target energy, so the comparison isolates the effect of
the counting mistake on *relative prioritization across content* (its actual
mechanism of harm -- m_c is content-dependent, worse for popular items, so
insertion counting systematically under-prioritizes exactly the traffic that
matters most) rather than conflating it with an overall energy-budget shift.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import LEARNED, ORACLE, calibrate_lambda, run_simulation
from preface.world import make_world

from .common import N_SEEDS_DEFAULT, series_dual, write_csv

N_SEEDS = N_SEEDS_DEFAULT
TARGET_ENERGY = 2.0
T_MICROBENCH = 50_000_000


def part1_isolated_bias(cfg, world):
    rng = np.random.default_rng(0)
    gamma_p = cfg.GAMMA * world.p_pop
    interests_all = np.zeros(cfg.N)
    pit_insertions = np.zeros(cfg.N)

    # vectorized single-slot PIT model: batch T slots at once
    batch = 200_000
    done = 0
    while done < T_MICROBENCH:
        n = min(batch, T_MICROBENCH - done)
        arrivals = rng.binomial(cfg.C, gamma_p, size=(n, cfg.N))
        interests_all += arrivals.sum(axis=0)
        pit_insertions += (arrivals > 0).sum(axis=0)
        done += n

    Y_all_interests = interests_all / T_MICROBENCH
    Y_pit_insertions = pit_insertions / T_MICROBENCH
    Y_true_rho = world.RHO
    Y_predicted_ratio = world.RHO / (1 - (1 - gamma_p) ** cfg.C)  # m_c

    empirical_ratio = Y_all_interests / Y_pit_insertions
    max_abs_err = np.max(np.abs(empirical_ratio - Y_predicted_ratio))
    print(f"max |empirical m_c - predicted m_c| = {max_abs_err:.6f} (T={T_MICROBENCH})")

    rank = np.arange(1, cfg.N + 1)
    rows = [[rank[c], Y_true_rho[c], Y_all_interests[c], Y_pit_insertions[c], Y_predicted_ratio[c]]
            for c in range(cfg.N)]
    headers = ["X_rank", "Y_true_rho", "Y_all_interests", "Y_pit_insertions", "Y_predicted_ratio"]
    write_csv("forwarding/2026_1learning_pit_bias.csv", headers, rows)
    return max_abs_err


def part2_impact(cfg, world):
    learned_cfg = cfg.with_(EXPLORE="epsilon")

    lam_oracle = calibrate_lambda(cfg, world, ORACLE, TARGET_ENERGY, seed=0)
    lam_correct = calibrate_lambda(learned_cfg.with_(PIT_COUNTING="correct"), world, LEARNED, TARGET_ENERGY, seed=0)
    lam_insertion = calibrate_lambda(learned_cfg.with_(PIT_COUNTING="insertion"), world, LEARNED, TARGET_ENERGY, seed=0)
    print(f"calibrated LAM: oracle={lam_oracle:.4f} correct={lam_correct:.4f} insertion={lam_insertion:.4f}")

    variants = {
        "oracle": (cfg.with_(LAM=lam_oracle), ORACLE),
        "learned_correct_counting": (learned_cfg.with_(LAM=lam_correct, PIT_COUNTING="correct"), LEARNED),
        "learned_insertion_counting": (learned_cfg.with_(LAM=lam_insertion, PIT_COUNTING="insertion"), LEARNED),
    }

    rows = []
    for name, (vcfg, spec) in variants.items():
        runs = [run_simulation(vcfg, world, spec, seed=s) for s in range(N_SEEDS)]
        sat_m, sat_se, sat_ci = series_dual(runs, "SAT")
        hr_m, hr_se, hr_ci = series_dual(runs, "HR")
        j_m, j_se, j_ci = series_dual(runs, "J_norm")
        rows.append([name, sat_m, sat_se, sat_ci, hr_m, hr_se, hr_ci, j_m, j_se, j_ci])
        print(f"{name:<28s} SAT={sat_m:.4f} HR={hr_m:.4f} J={j_m:.4f}")

    headers = ["X_policy", "Y_SAT", "Y_SAT_error", "Y_SAT_ci95", "Y_HR", "Y_HR_error", "Y_HR_ci95",
               "Y_J", "Y_J_error", "Y_J_ci95"]
    write_csv("forwarding/2026_1learning_pit_bias_impact.csv", headers, rows)


def main():
    cfg = forwarding_suite()
    world = make_world(cfg, np.random.default_rng(0))
    part1_isolated_bias(cfg, world)
    part2_impact(cfg, world)


if __name__ == "__main__":
    main()
