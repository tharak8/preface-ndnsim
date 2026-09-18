"""R26 -- NFD BestRoute/ASF as an external baseline, at matched energy.

Referee: the evaluation compares PreFACE against FRESH (its own s=0 ablation) and
against LA, which has no energy budget and is flat on the primary axis. Neither
is a competitive external scheme. This adds one.

Under Assumption 2 the FIB names one producer per Interest, so interface
*ranking* -- the whole of what separates BestRoute from ASF -- is degenerate and
the two strategies coincide. What survives is their retransmission behaviour:
re-express the Interest until its lifetime expires, at most once per
suppression interval, with no energy price in the decision. That is a strictly
stronger baseline than LA, which abandons after one attempt per duty-cycle
period.

The strategy has no shadow price to calibrate, so it is matched on the
suppression interval instead: sweeping RETX_INTERVAL traces its entire
achievable (energy, service) frontier, and PreFACE's operating point is placed
against that whole curve rather than against one arbitrary setting. Reporting
the frontier rather than a single point is deliberate -- it denies us the
choice of which setting to compare against.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, LA, NFD, ORACLE, run_simulation
from preface.world import make_world

from .common import write_csv
from .common_rev import agg, run_many

N_SEEDS = 10
INTERVALS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 24, 28, 32, 40, 50]
LAM_PREFACE, LAM_FRESH = 1.5930, 12.2131
METRICS = ["SAT", "HR", "J_norm", "mean_energy"]


def series(cfg, world, policy, seeds=N_SEEDS):
    runs = run_many([(cfg, world, policy, s) for s in range(seeds)])
    return {m: agg([r[m] for r in runs]) for m in METRICS}


def main():
    cfg0 = forwarding_suite()
    world = make_world(cfg0, np.random.default_rng(0))

    ours = {name: series(cfg0.with_(LAM=lam), world, pol)
            for name, pol, lam in (("preface", ORACLE, LAM_PREFACE),
                                   ("fresh", FRESH, LAM_FRESH),
                                   ("la", LA, cfg0.LAM))}
    for name, r in ours.items():
        print(f"{name:<6} energy={r['mean_energy'][0]:.3f}  SAT={r['SAT'][0]:.4f}  "
              f"HR={r['HR'][0]:.4f}  J={r['J_norm'][0]:.2f}", flush=True)

    target = ours["preface"]["mean_energy"][0]
    print(f"\nNFD BestRoute frontier (PreFACE spends {target:.3f} probes/slot)\n", flush=True)

    headers = ["X_retx_interval"]
    for m in METRICS:
        headers += [f"Y_{m}", f"Y_{m}_error", f"Y_{m}_ci95"]
    rows, frontier = [], []
    for r in INTERVALS:
        st = series(cfg0.with_(RETX_INTERVAL=r), world, NFD)
        rows.append([r] + [f"{x:.17g}" for m in METRICS for x in st[m]])
        frontier.append((st["mean_energy"][0], st["SAT"][0], st["HR"][0], st["J_norm"][0], r))
        print(f"  retx={r:<3} energy={st['mean_energy'][0]:.3f}  SAT={st['SAT'][0]:.4f}  "
              f"HR={st['HR'][0]:.4f}  J={st['J_norm'][0]:.2f}", flush=True)
    write_csv("forwarding/2026_1forwarding_nfd_frontier.csv", headers, rows)

    # interpolate the frontier at PreFACE's realised energy
    frontier.sort()
    e = [f[0] for f in frontier]
    print(f"\n--- at PreFACE's realised energy ({target:.3f} probes/slot) ---")
    for i, label in ((1, "SAT"), (2, "HR"), (3, "J")):
        v = float(np.interp(target, e, [f[i] for f in frontier]))
        mine = ours["preface"][{1: "SAT", 2: "HR", 3: "J_norm"}[i]][0]
        print(f"  {label:<4} NFD {v:.4f}   PreFACE {mine:.4f}   "
              f"PreFACE {'+' if mine > v else ''}{100*(mine/v-1):.1f}%")


if __name__ == "__main__":
    main()
