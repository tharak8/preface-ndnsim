"""R21 (referee M4) -- does the advantage survive a non-degenerate energy model?

Eq. (6) charges a probe the same whether or not it is answered, which is
scoping in the direction of the paper's own conclusion: the proposed policy
persists through failure runs and so pays a failure premium disproportionately
(its wasted-probe fraction is 0.437 against FRESH's 0.278 at the tight
setting). This sweeps the failure premium e^N/e^R and reports how far the
request-rate and catalogue crossings move.

Both policies are recalibrated to the same realised energy at every premium,
so the comparison stays matched-energy as the cost model changes.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, ORACLE

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many, world_factory

N_WORLDS = 5
N_SEEDS = 2
TARGET_ENERGY = 2.0
RATIOS = [1.0, 1.5, 2.0, 3.0]
POINTS = [("nominal", {}), ("gamma0.03", dict(GAMMA=0.03)), ("gamma0.05", dict(GAMMA=0.05)),
          ("N80", dict(N=80)), ("N100", dict(N=100))]


def main():
    base = forwarding_suite()
    acc = {}
    for w in range(N_WORLDS):
        for r in RATIOS:
            cfg_r = base.with_(E_FAIL_RATIO=r)
            world = world_factory(cfg_r, w)
            lam_p = calibrate_parallel(cfg_r, world, ORACLE, TARGET_ENERGY)
            lam_f = calibrate_parallel(cfg_r, world, FRESH, TARGET_ENERGY)
            for label, over in POINTS:
                cfg = cfg_r.with_(**over)
                wl = world_factory(cfg, w)
                rp = run_many([(cfg.with_(LAM=lam_p), wl, ORACLE, s) for s in range(N_SEEDS)])
                rf = run_many([(cfg.with_(LAM=lam_f), wl, FRESH, s) for s in range(N_SEEDS)])
                acc.setdefault((r, label), []).append(
                    (float(np.mean([x["SAT"] for x in rp])), float(np.mean([x["SAT"] for x in rf])),
                     float(np.mean([x["J_norm"] for x in rp])), float(np.mean([x["J_norm"] for x in rf]))))
        print(f"world {w} done", flush=True)

    rows = []
    print(f"\n{'e_fail/e_ok':>11} {'point':<10} {'SAT_PA':>8} {'SAT_FR':>8} {'gap%':>7} {'J gap%':>8} {'worlds PA ahead':>16}")
    for r in RATIOS:
        for label, _ in POINTS:
            a = np.array(acc[(r, label)])
            sp, sf, jp, jf = a.mean(axis=0)
            ahead = float((a[:, 0] > a[:, 1]).mean())
            rows.append([r, label, *agg(a[:, 0]), *agg(a[:, 1]), *agg(a[:, 2]), *agg(a[:, 3]), ahead])
            print(f"{r:>11.1f} {label:<10} {sp:>8.4f} {sf:>8.4f} {100*(sp/sf-1):>+7.1f} "
                  f"{100*(jp/jf-1):>+8.1f} {100*ahead:>15.0f}%")
    headers = ["X_efail_ratio", "X_point"]
    for n in ("SAT_proposed", "SAT_fresh", "J_proposed", "J_fresh"):
        headers += [f"Y_{n}", f"Y_{n}_error", f"Y_{n}_ci95"]
    headers += ["Y_frac_worlds_pa_ahead"]
    write_csv("forwarding/2026_1forwarding_energy_sensitivity.csv", headers, rows)


if __name__ == "__main__":
    main()
