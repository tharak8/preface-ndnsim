"""P3 -- Resident-set turnover instrumentation. The paper attributes large
analytical error at C_H<=2 to the quasi-static resident-set assumption
(Prop. 2 treats H, the top-C_H-by-rho_c set, as fixed) failing, but never
measures turnover directly. This instruments the actual dynamic evict-the-
minimum cache (with PIT-aggregation transients) rather than asserting the
attribution.

Instrumentation is done via a standalone slot loop (not a change to
preface/engine.py) that calls the same route_arrivals/forward_step_core/
expire_cache primitives the shared engine uses, diffing cache_born's key set
before/after each phase to detect admissions, LRU evictions, and freshness
expiries without touching the engine's own bookkeeping.
"""
from __future__ import annotations

import numpy as np

from preface.analytical import analytical_prediction_corrected
from preface.config import forwarding_suite
from preface.engine import SimState, expire_cache, forward_step_core, route_arrivals
from preface.world import make_world

from .common import N_SEEDS_DEFAULT, write_csv

N_SEEDS = N_SEEDS_DEFAULT
CH_VALUES = [1, 2, 5, 10, 15, 20, 30, 50]


def instrumented_run(cfg, world, seed):
    rng_arrivals = np.random.default_rng(seed)
    rng_net = np.random.default_rng(seed + 1)
    state = SimState.new(cfg.N)
    d0_fn = lambda c: world.D_TRUE[c]  # noqa: E731

    admission_slot: dict[int, int] = {}
    evictions = 0
    residencies: list[int] = []

    for t in range(cfg.T_SLOTS):
        route_arrivals(t, cfg, world, state, rng_arrivals)
        before = set(state.cache_born.keys())

        forward_step_core(
            t, cfg, world, state,
            rho_arr=world.RHO, n_arr=world.N_LINK, d0_fn=d0_fn,
            use_rho_weight=True, explore="none", rng_net=rng_net,
        )
        after_admit = set(state.cache_born.keys())

        for c in before - after_admit:  # evicted by the LRU rule inside _admit_to_cache
            evictions += 1
            if c in admission_slot:
                residencies.append(t - admission_slot.pop(c))
        for c in after_admit - before:  # freshly admitted this slot
            admission_slot[c] = t

        expire_cache(t, cfg, state)
        after_expire = set(state.cache_born.keys())
        for c in after_admit - after_expire:  # aged out
            if c in admission_slot:
                residencies.append(t - admission_slot.pop(c))

    SAT = state.served / state.issued
    return dict(evictions=evictions, residencies=residencies, SAT=SAT)


def main():
    cfg = forwarding_suite()
    world = make_world(cfg, np.random.default_rng(0))
    from preface.engine import ORACLE, calibrate_lambda
    lam = calibrate_lambda(cfg, world, ORACLE, 2.0, seed=0)
    cfg = cfg.with_(LAM=lam)

    rows = []
    for ch in CH_VALUES:
        cfg_ch = cfg.with_(C_H=ch)
        runs = [instrumented_run(cfg_ch, world, seed=s) for s in range(N_SEEDS)]

        evictions_per_lifetime = [r["evictions"] / cfg_ch.T_SLOTS * cfg_ch.T_D for r in runs]
        all_residencies = [res for r in runs for res in r["residencies"]]
        mean_residency = float(np.mean(all_residencies)) if all_residencies else float("nan")

        sat_sim = np.array([r["SAT"] for r in runs])
        sat_ana, _, _ = analytical_prediction_corrected(cfg_ch, world, True, lam)
        analytical_error = float(abs(sat_sim.mean() - sat_ana))

        rows.append([
            ch,
            float(np.mean(evictions_per_lifetime)),
            mean_residency,
            analytical_error,
        ])
        print(f"C_H={ch:>3d}  evictions/lifetime={np.mean(evictions_per_lifetime):.3f}  "
              f"mean_residency={mean_residency:.2f} slots (T_D={cfg_ch.T_D})  "
              f"SAT_sim={sat_sim.mean():.4f}  SAT_analytical={sat_ana:.4f}  |error|={analytical_error:.4f}")

    headers = ["X_cache_capacity", "Y_evictions_per_lifetime", "Y_mean_residency", "Y_analytical_error"]
    write_csv("forwarding/2026_1forwarding_turnover.csv", headers, rows)


if __name__ == "__main__":
    main()
