"""R13 (review item 10) -- the zero-skew control, over producer populations.

The s=0 tie is the paper's falsifiability test: with the demand weight constant
the proposed threshold *is* FRESH up to a rescaling of lambda, so any residual
difference is noise. That claim was quoted at seed level (0.1 combined errors),
which is the denominator review item 10 objects to -- and it is the one claim
where an inflated denominator makes the paper's case *easier*, since a tie is
easier to assert when the error bar is small.

Re-run at s=0 (the control), s=0.8 (nominal) and s=1.5 (the far end) across 20
independent producer populations, paired within a world.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, ORACLE

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many, world_factory

N_WORLDS = 20
N_SEEDS = 3
TARGET_ENERGY = 2.0
SKEWS = [0.0, 0.8, 1.5]
METRICS = ("SAT", "HR", "J_norm")


def main():
    base = forwarding_suite()
    per_world = {}

    for w in range(N_WORLDS):
        world_nom = world_factory(base, w)
        lam_p = calibrate_parallel(base, world_nom, ORACLE, TARGET_ENERGY)
        lam_f = calibrate_parallel(base, world_nom, FRESH, TARGET_ENERGY)

        tasks, index = [], []
        for sk in SKEWS:
            cfg_s = base.with_(S=sk)
            world_s = world_factory(cfg_s, w)
            for pol, lam in ((ORACLE, lam_p), (FRESH, lam_f)):
                for seed in range(N_SEEDS):
                    tasks.append((cfg_s.with_(LAM=lam), world_s, pol, seed))
                    index.append((sk, pol.name))
        res = run_many(tasks)

        acc = {}
        for key, r in zip(index, res):
            acc.setdefault(key, []).append(r)
        for sk in SKEWS:
            for met in METRICS:
                per_world.setdefault((sk, met), []).append(
                    (float(np.mean([r[met] for r in acc[(sk, "oracle")]])),
                     float(np.mean([r[met] for r in acc[(sk, "fresh")]]))))
        print(f"world {w} done", flush=True)

    headers = ["X_skew", "X_metric", "Y_proposed", "Y_proposed_error", "Y_proposed_ci95",
               "Y_fresh", "Y_fresh_error", "Y_fresh_ci95",
               "Y_diff", "Y_diff_error", "Y_diff_ci95", "Y_sigma_worlds",
               "Y_frac_worlds_pa_ahead"]
    rows = []
    for sk in SKEWS:
        for met in METRICS:
            arr = np.array(per_world[(sk, met)])
            diff = arr[:, 0] - arr[:, 1]
            m_p, se_p, ci_p = agg(arr[:, 0])
            m_f, se_f, ci_f = agg(arr[:, 1])
            m_d, se_d, ci_d = agg(diff)
            sig = m_d / se_d if se_d > 0 else float("inf")
            rows.append([sk, met, m_p, se_p, ci_p, m_f, se_f, ci_f, m_d, se_d, ci_d,
                         sig, float((diff > 0).mean())])
            print(f"s={sk} {met:<6} PA={m_p:.4f} FR={m_f:.4f} diff={m_d:+.4f}+-{se_d:.4f} "
                  f"({sig:+.1f} sigma over worlds, ahead in {100*(diff>0).mean():.0f}%)", flush=True)
    write_csv("forwarding/2026_1forwarding_skew_worlds.csv", headers, rows)


if __name__ == "__main__":
    main()
