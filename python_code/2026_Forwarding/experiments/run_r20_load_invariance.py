"""R20 (referee M13) -- is the operating region a function of aggregate load?

Demand enters the threshold only through rho_c = C*gamma*p_c, so the crossings
should be functions of C*gamma rather than of gamma at a fixed C. This sweeps
C at fixed C*gamma (the collapse test) and, for contrast, C at fixed gamma.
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
# (C, gamma) pairs: three at C*gamma = 10 (the nominal load) and three at 4
COLLAPSE = [(50, 0.20), (100, 0.10), (200, 0.05), (400, 0.025),
            (50, 0.08), (100, 0.04), (200, 0.02), (400, 0.01)]


def main():
    base = forwarding_suite()
    acc = {}
    for w in range(N_WORLDS):
        world = world_factory(base, w)
        lam_p = calibrate_parallel(base, world, ORACLE, TARGET_ENERGY)
        lam_f = calibrate_parallel(base, world, FRESH, TARGET_ENERGY)
        for C, g in COLLAPSE:
            cfg = base.with_(C=C, GAMMA=g)
            # World carries RHO = C*gamma*p_pop, so it must be rebuilt whenever
            # C or gamma changes -- reusing the nominal world would leave the
            # policy weighting by the nominal demand while arrivals follow the
            # swept one.
            wl = world_factory(cfg, w)
            rp = run_many([(cfg.with_(LAM=lam_p), wl, ORACLE, s) for s in range(N_SEEDS)])
            rf = run_many([(cfg.with_(LAM=lam_f), wl, FRESH, s) for s in range(N_SEEDS)])
            acc.setdefault((C, g), []).append(
                (float(np.mean([r["SAT"] for r in rp])), float(np.mean([r["SAT"] for r in rf])),
                 float(np.mean([r["HR"] for r in rp])), float(np.mean([r["HR"] for r in rf]))))
        print(f"world {w} done", flush=True)

    rows = []
    print(f"\n{'C':>5} {'gamma':>7} {'C*gamma':>8} {'SAT_PA':>8} {'SAT_FR':>8} {'gap%':>7} {'HR gap%':>8}")
    for C, g in COLLAPSE:
        a = np.array(acc[(C, g)])
        sp, sf, hp, hf = a.mean(axis=0)
        rows.append([C, g, C * g, *agg(a[:, 0]), *agg(a[:, 1]), *agg(a[:, 2]), *agg(a[:, 3])])
        print(f"{C:>5} {g:>7.3f} {C*g:>8.2f} {sp:>8.4f} {sf:>8.4f} "
              f"{100*(sp/sf-1):>+7.1f} {100*(hp/hf-1):>+8.1f}")
    headers = ["X_consumers", "X_gamma", "X_load"]
    for n in ("SAT_proposed", "SAT_fresh", "HR_proposed", "HR_fresh"):
        headers += [f"Y_{n}", f"Y_{n}_error", f"Y_{n}_ci95"]
    write_csv("forwarding/2026_1forwarding_load_invariance.csv", headers, rows)


if __name__ == "__main__":
    main()
