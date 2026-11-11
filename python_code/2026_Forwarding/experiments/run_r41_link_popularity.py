"""R41 -- correlation between an item's popularity and its producer's link quality.

Every other suite draws n_i independently of popularity rank. Here the same
per-world draw of link qualities is re-assigned to ranks with a controlled
correlation kappa between popularity and link quality:

  kappa = -1  the most popular items sit behind the worst links
  kappa =  0  the nominal, independent assignment (the draw is left untouched)
  kappa = +1  the most popular items sit behind the best links

Only the assignment changes; the multiset of n_i, the d_i, demand and seeds are
identical across kappa, so every column compares the same populations.

Protocol as R1: PreFACE runs at its nominal price, FRESH is bisected to
PreFACE's realized energy on each world and kappa, LA runs its own rule.
"""
from __future__ import annotations

import sys

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, LA, ORACLE, run_simulation

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many, world_factory

N_WORLDS = int(sys.argv[1]) if len(sys.argv) > 1 else 10
N_SEEDS = 3
LAM_PREFACE = 2.70
KAPPAS = (-1.0, -0.5, 0.0, 0.5, 1.0)
METRICS = ("SAT", "HR", "J_norm")


def reassign_links(world, kappa: float, world_id: int):
    """Re-order world.N_LINK over popularity ranks (index 0 = most popular)."""
    if kappa == 0.0:
        return world
    n = len(world.N_LINK)
    rng = np.random.default_rng(50_000 + world_id)
    # score high = good link; popularity enters through -rank (popular = high)
    z_pop = -(np.arange(n) - (n - 1) / 2) / (n / np.sqrt(12))
    score = kappa * z_pop + np.sqrt(1 - kappa**2) * rng.standard_normal(n)
    links = np.sort(world.N_LINK)                 # ascending
    out = np.empty(n)
    out[np.argsort(score)] = links                # lowest score gets the worst link
    w = world.__class__(**{**world.__dict__, "N_LINK": out})
    return w


def main():
    base = forwarding_suite()
    acc = {}
    for w in range(N_WORLDS):
        world0 = world_factory(base, w)
        for kappa in KAPPAS:
            world = reassign_links(world0, kappa, w)
            cfg_p = base.with_(LAM=LAM_PREFACE)
            e_target = run_simulation(cfg_p, world, ORACLE, seed=0)["mean_energy"]
            lam_f = calibrate_parallel(base, world, FRESH, e_target)
            tasks, index = [], []
            for pol, lam in ((ORACLE, LAM_PREFACE), (FRESH, lam_f), (LA, base.LAM)):
                for s in range(N_SEEDS):
                    tasks.append((base.with_(LAM=lam), world, pol, s))
                    index.append(pol.name)
            res = run_many(tasks)
            per = {}
            for name, r in zip(index, res):
                per.setdefault(name, []).append(r)
            for met in METRICS + ("mean_energy",):
                acc.setdefault((kappa, met), []).append(
                    tuple(float(np.mean([r[met] for r in per[p]])) for p in ("oracle", "fresh", "la")))
            pa, fr, la = acc[(kappa, "SAT")][-1]
            print(f"world {w} kappa {kappa:+.1f}: E*={e_target:.3f} lam_f={lam_f:.2f} "
                  f"SAT pa={pa:.3f} fr={fr:.3f} la={la:.3f}", flush=True)

    headers = ["X_kappa", "X_metric", "Y_proposed", "Y_proposed_error", "Y_fresh", "Y_fresh_error",
               "Y_la", "Y_la_error", "Y_rel_pa_fr", "Y_diff_pa_fr_error", "Y_frac_worlds_pa_ahead", "Y_n_worlds"]
    rows = []
    for kappa in KAPPAS:
        for met in METRICS + ("mean_energy",):
            arr = np.array(acc[(kappa, met)])
            m_pa, se_pa, _ = agg(arr[:, 0])
            m_fr, se_fr, _ = agg(arr[:, 1])
            m_la, se_la, _ = agg(arr[:, 2])
            _, se_d, _ = agg(arr[:, 0] - arr[:, 1])
            rel = 100 * (m_pa - m_fr) / m_fr if m_fr else float("nan")
            rows.append([kappa, met, m_pa, se_pa, m_fr, se_fr, m_la, se_la, rel, se_d,
                         float((arr[:, 0] > arr[:, 1]).mean()), N_WORLDS])
            print(f"kappa {kappa:+.1f} {met:<11} PA={m_pa:.4f} FR={m_fr:.4f} LA={m_la:.4f} "
                  f"PA/FR={rel:+.1f}%", flush=True)
    write_csv("r41_link_popularity.csv", headers, rows)


if __name__ == "__main__":
    main()
