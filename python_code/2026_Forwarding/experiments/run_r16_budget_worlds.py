"""R16 (review item 9) -- the tight-budget point over producer populations.

The largest advantage the paper quotes (54.5% SAT, 71.9% HR at B=1) comes from
the budget sweep, which is single-population. The tight-budget regime is
exactly where the mechanism is claimed to matter most, so it gets the same
denominator as everything else. Protocol matches the sweep: lambda calibrated
once per world at the nominal point, then held while B varies.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, LA, ORACLE

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many, world_factory

N_WORLDS = 20
N_SEEDS = 3
TARGET_ENERGY = 2.0
BUDGETS = [1, 2, 5, 10]
METRICS = ("SAT", "HR", "J_norm")


def main():
    base = forwarding_suite()
    per_world = {}
    for w in range(N_WORLDS):
        world = world_factory(base, w)
        lam_p = calibrate_parallel(base, world, ORACLE, TARGET_ENERGY)
        lam_f = calibrate_parallel(base, world, FRESH, TARGET_ENERGY)
        tasks, index = [], []
        for B in BUDGETS:
            cfg_b = base.with_(B=float(B))
            for pol, lam in ((ORACLE, lam_p), (FRESH, lam_f), (LA, base.LAM)):
                for s in range(N_SEEDS):
                    tasks.append((cfg_b.with_(LAM=lam), world, pol, s))
                    index.append((B, pol.name))
        res = run_many(tasks)
        acc = {}
        for k, r in zip(index, res):
            acc.setdefault(k, []).append(r)
        for B in BUDGETS:
            for met in METRICS:
                per_world.setdefault((B, met), []).append(tuple(
                    float(np.mean([r[met] for r in acc[(B, p)]]))
                    for p in ("oracle", "fresh", "la")))
        print(f"world {w} done", flush=True)

    headers = ["X_energy_budget", "X_metric", "Y_proposed", "Y_proposed_error",
               "Y_proposed_ci95", "Y_fresh", "Y_fresh_error", "Y_fresh_ci95",
               "Y_diff", "Y_diff_error", "Y_diff_ci95", "Y_sigma_worlds",
               "Y_frac_worlds_pa_ahead"]
    rows = []
    for B in BUDGETS:
        for met in METRICS:
            a = np.array(per_world[(B, met)])
            d = a[:, 0] - a[:, 1]
            m_p, se_p, ci_p = agg(a[:, 0]); m_f, se_f, ci_f = agg(a[:, 1])
            m_d, se_d, ci_d = agg(d)
            sig = m_d / se_d if se_d > 0 else float("inf")
            rows.append([B, met, m_p, se_p, ci_p, m_f, se_f, ci_f, m_d, se_d, ci_d,
                         sig, float((d > 0).mean())])
            print(f"B={B:<3} {met:<6} PA={m_p:.4f} FR={m_f:.4f} gap={100*(m_p/m_f-1):+.1f}% "
                  f"({sig:+.1f} sigma, ahead in {100*(d>0).mean():.0f}%)", flush=True)
    write_csv("forwarding/2026_1forwarding_budget_worlds.csv", headers, rows)


if __name__ == "__main__":
    main()
