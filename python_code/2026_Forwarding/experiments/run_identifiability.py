"""Change 3 -- identifiability under the threshold at the nominal operating
point. The task's own back-of-envelope estimate (from eq. 11 with the belief
recursion) was "about 8 of 50 ranks receive M>=2, around 12 receive exactly
M=1, roughly 30 never probed, covering about half the demand mass" --
computed here properly (compute_M, the same analytical worst-case retry count
already used for the E5/Mc_rank demo) rather than trusted, since the task
explicitly asked for that.

Emits 2026_1learning_identifiability.csv with X_rank, Y_M_admitted,
Y_identified, Y_rho, where Y_identified is 1 if M>=2 (both d and n
separately identifiable), 0.5 if M==1 (product only), 0 if never probed.
"""
from __future__ import annotations

import numpy as np

from preface.analytical import compute_M
from preface.config import forwarding_suite
from preface.engine import ORACLE, calibrate_lambda
from preface.world import make_world

from .common import write_csv

TARGET_ENERGY = 2.0


def main():
    cfg = forwarding_suite()
    world = make_world(cfg, np.random.default_rng(0))
    lam = calibrate_lambda(cfg, world, ORACLE, TARGET_ENERGY, seed=0)

    M = compute_M(cfg, world, use_rho=True, lam=lam)
    identified = np.where(M >= 2, 1.0, np.where(M == 1, 0.5, 0.0))
    rank = np.arange(1, cfg.N + 1)

    rows = [[int(rank[c]), int(M[c]), float(identified[c]), float(world.RHO[c])] for c in range(cfg.N)]
    write_csv("forwarding/2026_1learning_identifiability.csv",
              ["X_rank", "Y_M_admitted", "Y_identified", "Y_rho"], rows)

    n_ge2 = int((M >= 2).sum())
    n_eq1 = int((M == 1).sum())
    n_never = int((M == 0).sum())
    total_rho = world.RHO.sum()
    mass_ge2 = world.RHO[M >= 2].sum() / total_rho
    mass_ge1 = world.RHO[M >= 1].sum() / total_rho

    print(f"lambda (oracle, target energy {TARGET_ENERGY}) = {lam:.4f}")
    print(f"ranks with M>=2 (separately identifiable): {n_ge2}/{cfg.N}")
    print(f"ranks with M==1 (product only):            {n_eq1}/{cfg.N}")
    print(f"ranks never probed (M==0):                 {n_never}/{cfg.N}")
    print(f"demand mass covered by M>=2 ranks: {mass_ge2:.3f}")
    print(f"demand mass covered by M>=1 ranks: {mass_ge1:.3f}")
    print("\n(task's own estimate: ~8 M>=2, ~12 M==1, ~30 never probed, ~half the demand mass)")


if __name__ == "__main__":
    main()
