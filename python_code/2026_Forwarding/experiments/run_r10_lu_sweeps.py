"""R10 (review items 15, 16) -- the population-level comparison under the
paper's own retention rule.

R1 measured over 20 producer populations with LRU retention, which is what the
released sweeps use but not what Algorithm 1 specifies. The paper's central
claim is that the two layers cannot be evaluated apart, so the headline
comparison has to run over the cache the paper actually proposes. Same
protocol as R1 in every other respect, with RETENTION="lu".

This also removes the mismatch review item 16 raises: the analytical model
takes H to be the top-K items by (14), which is what LU converges to and what
LRU does not, so under LU the model and the simulation agree about what the
resident set is.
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
RETENTION = "lu"

CONFIGS = [
    ("nominal",        dict()),
    ("gamma0.02",      dict(GAMMA=0.02)),
    ("gamma0.03",      dict(GAMMA=0.03)),
    ("gamma0.05",      dict(GAMMA=0.05)),
    ("cacheK1",        dict(C_H=1)),
    ("cacheK2",        dict(C_H=2)),
    ("N80",            dict(N=80)),
    ("N90",            dict(N=90)),
    ("N100",           dict(N=100)),
    ("N80_ratio",      dict(N=80, C_H=16)),
    ("N90_ratio",      dict(N=90, C_H=18)),
    ("N100_ratio",     dict(N=100, C_H=20)),
]
METRICS = ("SAT", "HR", "J_norm")


def main():
    base = forwarding_suite().with_(RETENTION=RETENTION)
    per_world = {}

    for w in range(N_WORLDS):
        world_nom = world_factory(base, w)
        lam_p = calibrate_parallel(base, world_nom, ORACLE, TARGET_ENERGY)
        lam_f = calibrate_parallel(base, world_nom, FRESH, TARGET_ENERGY)

        tasks, index = [], []
        for label, over in CONFIGS:
            cfg_c = base.with_(**over)
            world_c = world_factory(cfg_c, w)
            for pol, lam in ((ORACLE, lam_p), (FRESH, lam_f), (LA, base.LAM)):
                for s in range(N_SEEDS):
                    tasks.append((cfg_c.with_(LAM=lam), world_c, pol, s))
                    index.append((label, pol.name))
        results = run_many(tasks)

        acc = {}
        for (label, pname), r in zip(index, results):
            acc.setdefault((label, pname), []).append(r)
        for label, _ in CONFIGS:
            for met in METRICS:
                per_world.setdefault((label, met), []).append(tuple(
                    float(np.mean([r[met] for r in acc[(label, p)]]))
                    for p in ("oracle", "fresh", "la")))
        print(f"world {w}: lam_p={lam_p:.4f} lam_f={lam_f:.4f} "
              f"nominal SAT pa={per_world[('nominal','SAT')][-1][0]:.4f} "
              f"fr={per_world[('nominal','SAT')][-1][1]:.4f}", flush=True)

    headers = ["X_config", "X_metric",
               "Y_proposed", "Y_proposed_error", "Y_proposed_ci95",
               "Y_fresh", "Y_fresh_error", "Y_fresh_ci95",
               "Y_la", "Y_la_error", "Y_la_ci95",
               "Y_diff_pa_fr", "Y_diff_pa_fr_error", "Y_diff_pa_fr_ci95",
               "Y_sigma_worlds", "Y_frac_worlds_pa_ahead", "Y_n_worlds"]
    rows = []
    for label, _ in CONFIGS:
        for met in METRICS:
            arr = np.array(per_world[(label, met)])
            diff = arr[:, 0] - arr[:, 1]
            m_pa, se_pa, ci_pa = agg(arr[:, 0])
            m_fr, se_fr, ci_fr = agg(arr[:, 1])
            m_la, se_la, ci_la = agg(arr[:, 2])
            m_d, se_d, ci_d = agg(diff)
            sigma = m_d / se_d if se_d > 0 else float("inf")
            rows.append([label, met, m_pa, se_pa, ci_pa, m_fr, se_fr, ci_fr,
                         m_la, se_la, ci_la, m_d, se_d, ci_d, sigma,
                         float((diff > 0).mean()), N_WORLDS])
            print(f"{label:<12} {met:<6} PA={m_pa:.4f}+-{se_pa:.4f} FR={m_fr:.4f}+-{se_fr:.4f} "
                  f"diff={m_d:+.4f}+-{se_d:.4f} ({sigma:+.1f} sigma, "
                  f"{100*(diff>0).mean():.0f}% of worlds PA ahead)", flush=True)
    write_csv("forwarding/2026_1forwarding_multiworld_lu.csv", headers, rows)


if __name__ == "__main__":
    main()
