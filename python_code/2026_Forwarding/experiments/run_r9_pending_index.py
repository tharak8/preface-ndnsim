"""R9 (review item 14) -- does substituting the pending count for rho_c in the
admission index close the envelope gap?

Section X-M decomposes the ~20x gap between lambda* and dJ*/dB into a
cache-seeding term (~2.7x) and a batch-versus-rate term (demand-weighted
m_c/rho_c = 5.5x). The second is removable at no extra state: the router
already holds the pending count in the PIT. cfg.INDEX="pending" makes the gain
rho_c -> |waiting(c)|.

Two questions, both answered here:
  (a) does it move the envelope ratio, and
  (b) does it cost or buy service at the nominal operating point?
Both indices are calibrated to the same realised energy throughout.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import ORACLE, run_simulation
from preface.world import make_world

from .common import write_csv
from .common_rev import N_WORKERS, agg, calibrate_parallel, head_tail_jain, run_many

from concurrent.futures import ProcessPoolExecutor

B_GRID = np.arange(0.5, 4.51, 0.5)
N_SEEDS = 10
TARGET_ENERGY = 2.0


def _j(args):
    cfg, world, lam, seed = args
    return run_simulation(cfg.with_(LAM=lam), world, ORACLE, seed=seed)["J_norm"]


def envelope_ratio(cfg, world, tag):
    lam = [calibrate_parallel(cfg, world, ORACLE, float(B), iters=16) for B in B_GRID]
    tasks = [(cfg, world, lam[i], s) for i in range(len(B_GRID)) for s in range(N_SEEDS)]
    with ProcessPoolExecutor(max_workers=N_WORKERS) as ex:
        js = list(ex.map(_j, tasks, chunksize=1))
    J = np.array(js).reshape(len(B_GRID), N_SEEDS).mean(axis=1)
    lam = np.array(lam)
    h = B_GRID[1] - B_GRID[0]
    dJ = np.full(len(B_GRID), np.nan)
    dJ[1:-1] = (J[2:] - J[:-2]) / (2 * h)
    dJ[0] = (J[1] - J[0]) / h
    dJ[-1] = (J[-1] - J[-2]) / h
    dJ_slot = dJ * cfg.C * cfg.GAMMA
    ratio = dJ_slot[1:-1] / lam[1:-1]
    print(f"[{tag}] mean (dJ_slot/dB)/lambda* over the interior = {ratio.mean():.2f} "
          f"(min {ratio.min():.2f}, max {ratio.max():.2f})", flush=True)
    return lam, J, dJ_slot, float(ratio.mean())


def main():
    cfg = forwarding_suite()
    world = make_world(cfg, np.random.default_rng(0))

    rows = []
    summary = {}
    for index in ("rho", "pending"):
        cfg_i = cfg.with_(INDEX=index)

        lam_nom = calibrate_parallel(cfg_i, world, ORACLE, TARGET_ENERGY)
        runs = run_many([(cfg_i.with_(LAM=lam_nom), world, ORACLE, s) for s in range(N_SEEDS)])
        ht = [head_tail_jain(cfg_i, world, r) for r in runs]
        sat, hr, j = (agg([r["SAT"] for r in runs]), agg([r["HR"] for r in runs]),
                      agg([r["J_norm"] for r in runs]))
        print(f"[{index}] nominal: lam={lam_nom:.4f} SAT={sat[0]:.4f} HR={hr[0]:.4f} "
              f"J={j[0]:.4f} head={np.mean([h[0] for h in ht]):.4f} "
              f"tail={np.mean([h[1] for h in ht]):.4f} Jain={np.mean([h[2] for h in ht]):.4f}", flush=True)

        lam, J, dJ_slot, mean_ratio = envelope_ratio(cfg_i, world, index)
        summary[index] = dict(sat=sat, hr=hr, j=j, ratio=mean_ratio, lam_nom=lam_nom,
                              head=agg([h[0] for h in ht]), tail=agg([h[1] for h in ht]),
                              jain=agg([h[2] for h in ht]))
        for i, B in enumerate(B_GRID):
            rows.append([index, float(B), float(lam[i]), float(J[i]), float(dJ_slot[i]),
                         float(dJ_slot[i] / lam[i])])

    write_csv("forwarding/2026_1forwarding_pending_index.csv",
              ["X_index", "X_budget", "Y_lambda_star", "Y_J_star",
               "Y_dJ_dB_perslot", "Y_ratio"], rows)

    r, p = summary["rho"], summary["pending"]
    ce = float(np.hypot(r["sat"][1], p["sat"][1]))
    print(f"\nSAT: rho={r['sat'][0]:.4f} pending={p['sat'][0]:.4f} "
          f"diff={p['sat'][0]-r['sat'][0]:+.4f} ({(p['sat'][0]-r['sat'][0])/ce:+.1f} sigma)", flush=True)
    print(f"envelope ratio: rho={r['ratio']:.2f} pending={p['ratio']:.2f}", flush=True)


if __name__ == "__main__":
    main()
