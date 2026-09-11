"""R14 (review item 15) -- the pending-count index over producer populations.

Section X-M's negative result (a better coefficient for the envelope identity
is a worse weight for the policy) was measured in one producer population with
seed-level dispersion, which is the denominator Section X-C exists to reject.
Paired over 20 populations, both indices calibrated to the same realised
energy in each.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import ORACLE

from .common import write_csv
from .common_rev import agg, calibrate_parallel, head_tail_jain, run_many, world_factory

N_WORLDS = 20
N_SEEDS = 3
TARGET_ENERGY = 2.0


def main():
    base = forwarding_suite()
    rows_per_world = []
    for w in range(N_WORLDS):
        world = world_factory(base, w)
        rec = {}
        for index in ("rho", "pending"):
            cfg = base.with_(INDEX=index)
            lam = calibrate_parallel(cfg, world, ORACLE, TARGET_ENERGY)
            runs = run_many([(cfg.with_(LAM=lam), world, ORACLE, s) for s in range(N_SEEDS)])
            ht = [head_tail_jain(cfg, world, r) for r in runs]
            rec[index] = (float(np.mean([r["SAT"] for r in runs])),
                          float(np.mean([r["HR"] for r in runs])),
                          float(np.mean([r["J_norm"] for r in runs])),
                          float(np.mean([h[2] for h in ht])),
                          float(np.mean([h[1] for h in ht])))
        rows_per_world.append(rec)
        print(f"world {w}: rho SAT={rec['rho'][0]:.4f} pending SAT={rec['pending'][0]:.4f} "
              f"| rho Jain={rec['rho'][3]:.4f} pending Jain={rec['pending'][3]:.4f}", flush=True)

    names = ["SAT", "HR", "J", "Jain", "tail_SAT"]
    headers = ["X_metric", "Y_rho", "Y_rho_error", "Y_rho_ci95",
               "Y_pending", "Y_pending_error", "Y_pending_ci95",
               "Y_diff", "Y_diff_error", "Y_diff_ci95", "Y_sigma_worlds",
               "Y_frac_worlds_pending_ahead"]
    rows = []
    for k, name in enumerate(names):
        a = np.array([r["rho"][k] for r in rows_per_world])
        b = np.array([r["pending"][k] for r in rows_per_world])
        d = b - a
        m_a, se_a, ci_a = agg(a); m_b, se_b, ci_b = agg(b); m_d, se_d, ci_d = agg(d)
        sig = m_d / se_d if se_d > 0 else float("inf")
        rows.append([name, m_a, se_a, ci_a, m_b, se_b, ci_b, m_d, se_d, ci_d, sig,
                     float((d > 0).mean())])
        print(f"{name:<9} rho={m_a:.4f} pending={m_b:.4f} diff={m_d:+.4f}+-{se_d:.4f} "
              f"({sig:+.1f} sigma over worlds, pending ahead in {100*(d>0).mean():.0f}%)", flush=True)
    write_csv("forwarding/2026_1forwarding_pending_worlds.csv", headers, rows)


if __name__ == "__main__":
    main()
