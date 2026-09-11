"""R30 -- the regime the link-aware exponent was designed for.

Everywhere else in this paper CALU is measured against LU in worlds where
popularity varies, so rho_c does most of the discriminating and the exponent is
a correction on top of it. That is not the case alpha=1 was built to make. Its
argument is: an item behind a poor link costs 1/n_i probes to re-acquire, so
when two items are otherwise equally valuable, keep the expensive one.

This isolates that argument by removing the other signal. With Zipf skew s=0
every item has the same rho_c = C*gamma/N, so rho cancels out of both utilities
and

    U_LU(c)   = R_c            (rank by residual freshness alone)
    U_CALU(c) = R_c / n_{i(c)} (rank by freshness per unit of re-acquisition cost)

Link quality is the only thing left that distinguishes items, spanning 80x in
this suite. If the exponent is worth anything anywhere, it is worth something
here, and the size of the effect here is an upper bound on what it can
contribute when popularity is also varying.

Reported alongside a mechanism check: the mean n_i of the resident set. CALU
should hold items behind worse links than LU does, by construction; if it does
not, the utility is not doing what it claims.
"""
from __future__ import annotations

import numpy as np

from preface.config import caching_suite
from preface.engine import ORACLE, SimState, expire_cache, route_arrivals, run_simulation
from preface.engine import forward_step_core
from preface.world import make_world

from .common import write_csv
from .common_rev import agg, run_many

N_SEEDS = 20
CAPACITIES = [2, 3, 4, 5, 6, 8, 10]
RULES = ["lru", "lfu", "lu", "calu"]
METRICS = ["SAT", "HR", "J_norm"]
FIXED_LAM = 0.005


def calibrate(cfg, world, target, lo=0.0, hi=2.0, iters=30, seed=0):
    for _ in range(iters):
        mid = (lo + hi) / 2
        if run_simulation(cfg.with_(LAM=mid), world, ORACLE, seed=seed)["mean_energy"] > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def resident_link_quality(cfg, world, lam, seed=0):
    """Mean n_i over the resident set, sampled every T_D slots."""
    rng_a = np.random.default_rng(seed)
    rng_n = np.random.default_rng(seed + 1000)
    st = SimState.new(cfg.N)
    cfg = cfg.with_(LAM=lam)
    tot, cnt = 0.0, 0
    for t in range(cfg.T_SLOTS):
        route_arrivals(t, cfg, world, st, rng_a)
        forward_step_core(t, cfg, world, st, rho_arr=world.RHO, n_arr=world.N_LINK,
                          d0_fn=lambda c: world.D_TRUE[c], use_rho_weight=True,
                          explore="none", rng_net=rng_n)
        expire_cache(t, cfg, st)
        if st.cache_born and t % cfg.T_D == 0:
            tot += float(np.mean([world.N_LINK[c] for c in st.cache_born]))
            cnt += 1
    return tot / max(cnt, 1)


def main():
    # s=0: every item equally popular, so rho cancels from both utilities.
    cfg0 = caching_suite().with_(S=0.0)
    world = make_world(cfg0, np.random.default_rng(0))
    print(f"uniform popularity: rho in [{world.RHO.min():.4f},{world.RHO.max():.4f}], "
          f"n_i in [{world.N_LINK.min():.3f},{world.N_LINK.max():.3f}] "
          f"({world.N_LINK.max()/world.N_LINK.min():.0f}x spread)\n", flush=True)

    headers = ["X_cache_capacity"]
    for r in RULES:
        for m in METRICS:
            headers += [f"Y_{r}_{m}", f"Y_{r}_{m}_error", f"Y_{r}_{m}_ci95"]
    rows = []
    for K in CAPACITIES:
        target = float(np.mean([
            run_simulation(cfg0.with_(C_H=K, RETENTION="lu", LAM=FIXED_LAM), world, ORACLE, seed=s)["mean_energy"]
            for s in range(3)]))
        row, st = [K], {}
        for rule in RULES:
            cfg = cfg0.with_(C_H=K, RETENTION=rule)
            lam = calibrate(cfg, world, target)
            runs = run_many([(cfg.with_(LAM=lam), world, ORACLE, s) for s in range(N_SEEDS)])
            st[rule] = {m: agg([r[m] for r in runs]) for m in METRICS}
            st[rule]["lam"] = lam
            for m in METRICS:
                row += [f"{x:.17g}" for x in st[rule][m]]
        rows.append(row)
        d = st["calu"]["SAT"][0] - st["lu"]["SAT"][0]
        sg = float(np.hypot(st["calu"]["SAT"][1], st["lu"]["SAT"][1])) or 1e-12
        dh = st["calu"]["HR"][0] - st["lu"]["HR"][0]
        sh = float(np.hypot(st["calu"]["HR"][1], st["lu"]["HR"][1])) or 1e-12
        print(f"K={K:<3} " + "  ".join(f"{r}={st[r]['SAT'][0]:.4f}" for r in RULES)
              + f"   CALU-LU SAT={d:+.4f}({d/sg:+.1f}s) HR={dh:+.4f}({dh/sh:+.1f}s)",
              flush=True)
    write_csv("forwarding/2026_1caching_isolated.csv", headers, rows)

    print("\nmechanism check -- mean n_i of the resident set at K=6:", flush=True)
    for rule in ("lu", "calu"):
        cfg = cfg0.with_(C_H=6, RETENTION=rule)
        lam = calibrate(cfg, world, float(np.mean([
            run_simulation(cfg0.with_(C_H=6, RETENTION="lu", LAM=FIXED_LAM), world, ORACLE, seed=s)["mean_energy"]
            for s in range(3)])))
        print(f"  {rule:5s} {resident_link_quality(cfg, world, lam):.4f}", flush=True)


if __name__ == "__main__":
    main()
