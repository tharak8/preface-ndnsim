"""R37 -- does pricing the premium *into the rule* buy anything, or is it just
the accounting?

R36 charges a failed probe more than a successful one and lets the admission
rule see that. Those are two separate changes, and a reviewer is entitled to
ask which one the effect comes from. This isolates them:

  premium-blind  PRICE_PREMIUM=False -- the rule prices every probe at e^R, as
                 Eq. (6) does, while the accounting charges e^N on a failure.
                 This is the honest version of the old model under the new
                 cost: it pays the premium without ever deciding differently.
  premium-aware  PRICE_PREMIUM=True  -- the rule prices a probe at its expected
                 energy e_bar_i = d_i n_i e^R + (1 - d_i n_i) e^N, so a probe
                 with a low chance of an answer has to clear a higher bar.

Both are recalibrated to the same realised energy at every premium, so the
comparison is matched-energy and the only difference is what the rule knows.
FRESH is carried at the same premium as the reference the paper quotes against.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, ORACLE

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many, world_factory

N_WORLDS = 10
N_SEEDS = 3
TARGET_ENERGY = 2.0
RATIOS = [1.0, 1.5, 2.0, 3.0, 4.0]
METRICS = ("SAT", "HR", "J_norm")


def main():
    base = forwarding_suite()
    acc: dict = {}

    for w in range(N_WORLDS):
        for r in RATIOS:
            cfg_aware = base.with_(E_FAIL_RATIO=r, PRICE_PREMIUM=True)
            cfg_blind = base.with_(E_FAIL_RATIO=r, PRICE_PREMIUM=False)
            world = world_factory(base, w)

            tasks, index = [], []
            for label, cfg, pol in (("aware", cfg_aware, ORACLE),
                                    ("blind", cfg_blind, ORACLE),
                                    ("fresh", cfg_aware, FRESH)):
                lam = calibrate_parallel(cfg, world, pol, TARGET_ENERGY)
                for s in range(N_SEEDS):
                    tasks.append((cfg.with_(LAM=lam), world, pol, s))
                    index.append(label)
            res = run_many(tasks)

            grouped: dict = {}
            for k, out in zip(index, res):
                grouped.setdefault(k, []).append(out)
            for label in ("aware", "blind", "fresh"):
                for met in METRICS + ("mean_energy",):
                    acc.setdefault((r, label, met), []).append(
                        float(np.mean([o[met] for o in grouped[label]])))
        print(f"world {w} done", flush=True)

    rows = []
    print(f"\n{'premium':>8} {'SAT aware':>10} {'SAT blind':>10} {'aware-blind%':>13} "
          f"{'SAT fresh':>10} {'aware/fresh%':>13} {'E aware':>8} {'E blind':>8}")
    for r in RATIOS:
        a = np.array(acc[(r, "aware", "SAT")])
        b = np.array(acc[(r, "blind", "SAT")])
        f = np.array(acc[(r, "fresh", "SAT")])
        ea = float(np.mean(acc[(r, "aware", "mean_energy")]))
        eb = float(np.mean(acc[(r, "blind", "mean_energy")]))
        gain = 100 * (a.mean() / b.mean() - 1)
        vs_fresh = 100 * (a.mean() / f.mean() - 1)
        print(f"{r:>8.2f} {a.mean():>10.4f} {b.mean():>10.4f} {gain:>+12.2f}% "
              f"{f.mean():>10.4f} {vs_fresh:>+12.2f}% {ea:>8.3f} {eb:>8.3f}")
        row = [r]
        for label in ("aware", "blind", "fresh"):
            for met in METRICS:
                row += list(agg(acc[(r, label, met)]))
        row += [gain, vs_fresh, float((a > b).mean())]
        rows.append(row)

    headers = ["X_efail_ratio"]
    for label in ("aware", "blind", "fresh"):
        for met in METRICS:
            headers += [f"Y_{label}_{met}", f"Y_{label}_{met}_error", f"Y_{label}_{met}_ci95"]
    headers += ["Y_aware_over_blind_pct", "Y_aware_over_fresh_pct", "Y_frac_worlds_aware_ahead"]
    write_csv("forwarding/2026_1forwarding_premium_aware.csv", headers, rows)


if __name__ == "__main__":
    main()
