"""R27 -- PreFACE against NFD BestRoute as frontiers, not as points.

Both schemes have one knob that trades energy for service: PreFACE's shadow price
lambda, BestRoute's retransmission suppression interval. Comparing them at a
single setting each lets the choice of setting decide the answer, so this
sweeps both and reports, for a sequence of energy budgets, the best each can do
without exceeding it. That is the comparison a referee can neither tune nor
dismiss.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, NFD, ORACLE
from preface.world import make_world

from .common import write_csv
from .common_rev import agg, run_many

N_SEEDS = 10
METRICS = ["SAT", "HR", "J_norm", "mean_energy"]
LAMBDAS = [0.3, 0.6, 1.0, 1.3, 1.6, 2.0, 2.5, 3.2, 4.0, 5.5, 8.0]
INTERVALS = [6, 8, 10, 12, 14, 16, 18, 20, 24, 28, 32, 36, 40]
BUDGETS = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5]


def pt(cfg, pol, world):
    runs = run_many([(cfg, world, pol, s) for s in range(N_SEEDS)])
    return {m: agg([r[m] for r in runs]) for m in METRICS}


def main():
    cfg0 = forwarding_suite()
    world = make_world(cfg0, np.random.default_rng(0))

    preface = [pt(cfg0.with_(LAM=l), ORACLE, world) for l in LAMBDAS]
    print("PreFACE frontier (lambda)", flush=True)
    for l, d in zip(LAMBDAS, preface):
        print(f"  lam={l:<5} energy={d['mean_energy'][0]:.3f} SAT={d['SAT'][0]:.4f} "
              f"HR={d['HR'][0]:.4f} J={d['J_norm'][0]:.2f}", flush=True)

    nfd = [pt(cfg0.with_(RETX_INTERVAL=r), NFD, world) for r in INTERVALS]
    print("\nNFD BestRoute frontier (suppression interval)", flush=True)
    for r, d in zip(INTERVALS, nfd):
        print(f"  retx={r:<3} energy={d['mean_energy'][0]:.3f} SAT={d['SAT'][0]:.4f} "
              f"HR={d['HR'][0]:.4f} J={d['J_norm'][0]:.2f}", flush=True)

    print("\n--- best achievable at or below each energy budget ---", flush=True)
    print(f"{'budget':>7} | {'PA SAT':>8}{'NFD SAT':>9} | {'PA HR':>8}{'NFD HR':>8} | "
          f"{'PA J':>7}{'NFD J':>7}", flush=True)
    rows = []
    for B in BUDGETS:
        row = [B]
        out = []
        for key in ("SAT", "HR", "J_norm"):
            for pool in (preface, nfd):
                v = [d[key][0] for d in pool if d["mean_energy"][0] <= B]
                best = max(v) if v else float("nan")
                out.append(best); row.append(f"{best:.17g}")
        rows.append(row)
        print(f"{B:>7.1f} | {out[0]:>8.4f}{out[1]:>9.4f} | {out[2]:>8.4f}{out[3]:>8.4f} | "
              f"{out[4]:>7.2f}{out[5]:>7.2f}", flush=True)
    write_csv("forwarding/2026_1forwarding_frontier_envelope.csv",
              ["X_budget", "Y_preface_SAT", "Y_nfd_SAT", "Y_preface_HR", "Y_nfd_HR",
               "Y_preface_J", "Y_nfd_J"], rows)


if __name__ == "__main__":
    main()
