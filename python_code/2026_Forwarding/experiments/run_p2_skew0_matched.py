"""P2 -- Zero-skew control at matched energy.

At s=0, p_pop is uniform so RHO[c] = C*GAMMA/N is the *same constant* for
every content. The proposed rule's gain (rho_c*belief*n*remaining -
lambda_p*C_ENERGY) is then a positive affine rescaling of FRESH's gain
(belief*n*remaining - lambda_f*C_ENERGY): the two induce *identical*
admission decisions whenever lambda_p = RHO_const * lambda_f, and identical
decisions trivially produce identical realised energy. So matching energy at
s=0 is not merely "fair" the way it is elsewhere in this codebase -- it
should make the two policies' decisions coincide exactly (up to sampling
noise and tie-breaking on equal gains), and SAT/HR should tie.

The existing skew sweep (PreFACE_forwarding.ipynb cell 60) calibrates LAM
*once*, at the S_BASE=0.8 baseline, and holds it fixed across the whole skew
sweep including s=0 -- so at s=0 specifically, lambda_p/RHO_const generally
does NOT equal lambda_f (both were tuned for the s=0.8 popularity shape),
and decisions diverge even though they need not. This experiment recalibrates
both policies fresh *at s=0 itself*, across a range of target energies, to
test whether that closes the SAT gap.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, ORACLE, calibrate_lambda, run_simulation
from preface.world import make_world

from .common import N_SEEDS_DEFAULT, series_dual, write_csv

N_SEEDS = N_SEEDS_DEFAULT
TARGET_ENERGIES = [0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 4.9]


def main():
    cfg = forwarding_suite(S=0.0)
    world = make_world(cfg, np.random.default_rng(0))
    assert np.allclose(world.RHO, world.RHO[0]), "s=0 should give uniform RHO across content"

    rows = []
    combined_se = []
    print(f"{'target_E':>10}{'lam_p':>10}{'lam_f':>10}{'SAT_p':>9}{'SAT_f':>9}{'HR_p':>9}{'HR_f':>9}")
    for target_e in TARGET_ENERGIES:
        lam_p = calibrate_lambda(cfg, world, ORACLE, target_e, seed=0)
        lam_f = calibrate_lambda(cfg, world, FRESH, target_e, seed=0)

        runs_p = [run_simulation(cfg.with_(LAM=lam_p), world, ORACLE, seed=s) for s in range(N_SEEDS)]
        runs_f = [run_simulation(cfg.with_(LAM=lam_f), world, FRESH, seed=s) for s in range(N_SEEDS)]

        sat_p_m, sat_p_se, sat_p_ci = series_dual(runs_p, "SAT")
        sat_f_m, sat_f_se, sat_f_ci = series_dual(runs_f, "SAT")
        hr_p_m, hr_p_se, hr_p_ci = series_dual(runs_p, "HR")
        hr_f_m, hr_f_se, hr_f_ci = series_dual(runs_f, "HR")

        rows.append([
            target_e,
            sat_p_m, sat_p_se, sat_p_ci, sat_f_m, sat_f_se, sat_f_ci,
            hr_p_m, hr_p_se, hr_p_ci, hr_f_m, hr_f_se, hr_f_ci,
        ])
        combined_se.append(np.sqrt(sat_p_se ** 2 + sat_f_se ** 2))
        print(f"{target_e:>10.2f}{lam_p:>10.4f}{lam_f:>10.4f}{sat_p_m:>9.4f}{sat_f_m:>9.4f}"
              f"{hr_p_m:>9.4f}{hr_f_m:>9.4f}")

    headers = ["X_target_energy",
               "Y_proposed_SAT", "Y_proposed_SAT_error", "Y_proposed_SAT_ci95",
               "Y_fresh_SAT", "Y_fresh_SAT_error", "Y_fresh_SAT_ci95",
               "Y_proposed_HR", "Y_proposed_HR_error", "Y_proposed_HR_ci95",
               "Y_fresh_HR", "Y_fresh_HR_error", "Y_fresh_HR_ci95"]
    write_csv("forwarding/2026_1forwarding_skew0_matched.csv", headers, rows)

    max_sat_gap = max(abs(r[1] - r[4]) for r in rows)
    print(f"\nmax |SAT_proposed - SAT_fresh| across target energies = {max_sat_gap:.4f}")
    print(f"combined SEM at that point: {combined_se[np.argmax([abs(r[1]-r[4]) for r in rows])]:.4f}")
    if max_sat_gap < 0.01:
        print("Ties closely once matched at s=0 itself -- confirms the common-lambda artifact explanation.")
    else:
        print("Does NOT tie even after matching energy at s=0 -- report this as a real finding, not an artifact.")


if __name__ == "__main__":
    main()
