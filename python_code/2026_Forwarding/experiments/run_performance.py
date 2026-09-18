"""Part 4 -- Performance. The paper claims O(1) per admission test and
O(|U| + log C_H) per slot (|U| = number of pending episodes this slot).
Measure wall-clock/slot and peak RSS across a range of problem sizes (N,
C_H) to see whether measured scaling is consistent with that claim, rather
than just asserting it.
"""
from __future__ import annotations

import json

import numpy as np

from preface.config import forwarding_suite
from preface.engine import LEARNED, ORACLE, run_simulation
from preface.world import make_world

from .common import OUTPUT_ROOT, Timer

SIZES = [(25, 5), (50, 10), (100, 20), (200, 40)]  # (N, C_H), ratio held at the baseline's 0.2
T_SLOTS_PERF = 5000


def measure(cfg, world, policy):
    with Timer() as timer:
        run_simulation(cfg, world, policy, seed=0)
    per_slot_us = timer.wall_seconds / cfg.T_SLOTS * 1e6
    return timer.wall_seconds, per_slot_us, timer.peak_rss_bytes


def main():
    rows = []
    for N, C_H in SIZES:
        cfg = forwarding_suite(N=N, C_H=C_H, T_SLOTS=T_SLOTS_PERF, C=int(200 * N / 50))
        world = make_world(cfg, np.random.default_rng(0))

        wall_o, per_slot_o, rss_o = measure(cfg, world, ORACLE)
        wall_l, per_slot_l, rss_l = measure(cfg, world, LEARNED)

        rows.append(dict(N=N, C_H=C_H, C=cfg.C,
                          oracle_wall_s=wall_o, oracle_us_per_slot=per_slot_o, oracle_peak_rss_mb=rss_o / 1e6,
                          learned_wall_s=wall_l, learned_us_per_slot=per_slot_l, learned_peak_rss_mb=rss_l / 1e6))
        print(f"N={N:>4d} C_H={C_H:>3d}  oracle: {per_slot_o:.1f} us/slot, {rss_o/1e6:.1f} MB peak RSS  |  "
              f"learned: {per_slot_l:.1f} us/slot, {rss_l/1e6:.1f} MB peak RSS")

    out_path = OUTPUT_ROOT / "performance.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(rows, f, indent=2)
    print(f"wrote {out_path}")

    # rough scaling check: per-slot time should grow much slower than O(N^2)
    ratios = [rows[i]["oracle_us_per_slot"] / rows[0]["oracle_us_per_slot"] for i in range(len(rows))]
    size_ratios = [SIZES[i][0] / SIZES[0][0] for i in range(len(rows))]
    print("\nsize ratio vs. time ratio (oracle):")
    for sr, tr in zip(size_ratios, ratios):
        print(f"  size x{sr:.1f} -> time x{tr:.2f}")


if __name__ == "__main__":
    main()
