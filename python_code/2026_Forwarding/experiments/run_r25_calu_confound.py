"""R25 -- is CALU's caching-suite advantage the exponent, or a confound?

R23 found CALU ahead of LU at every capacity in the caching suite. Two facts
then cast doubt on reading that as evidence for pricing link quality:

  1. LFU -- pure request frequency, no knowledge of links at all -- matches
     CALU everywhere (never more than 2.0 sigma apart, sign flipping).
  2. In that suite popularity and link quality are anti-correlated at
     Spearman -0.750: the ten most popular items sit behind links averaging
     n=0.046 against 0.445 for the rest.

Under (2), dividing by n_{i(c)} is nearly the same operation as multiplying by
popularity, so CALU may be winning as a popularity rule wearing a cost term's
clothing. This breaks the tie by permuting n_i across producers, which keeps
the marginal distribution of link quality exactly as it was -- same 80x spread,
same bimodality -- while destroying its rank correlation with demand.

If the advantage is the exponent, it survives the permutation. If it is the
confound, it vanishes.
"""
from __future__ import annotations

import numpy as np
from scipy import stats

from preface.config import caching_suite
from preface.engine import ORACLE, run_simulation
from preface.world import World, make_world

from .common import write_csv
from .common_rev import agg, run_many

N_SEEDS = 20
CAPACITIES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
RULES = ["lru", "lfu", "lu", "calu"]
METRICS = ["SAT", "HR", "J_norm"]
FIXED_LAM = 0.005


def calibrate(cfg, world, target, lo=0.0, hi=0.05, iters=24, seed=0):
    for _ in range(iters):
        mid = (lo + hi) / 2
        if run_simulation(cfg.with_(LAM=mid), world, ORACLE, seed=seed)["mean_energy"] > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def decorrelated(world, seed=17):
    """Same link qualities, reassigned to producers at random."""
    rng = np.random.default_rng(seed)
    return World(D_TRUE=world.D_TRUE, N_LINK=rng.permutation(world.N_LINK),
                 p_pop=world.p_pop, RHO=world.RHO, OFFSET=world.OFFSET,
                 PERIOD_ON=world.PERIOD_ON)


def sweep(cfg0, world, target, tag):
    headers = ["X_cache_capacity"]
    for r in RULES:
        for m in METRICS:
            headers += [f"Y_{r}_{m}", f"Y_{r}_{m}_error", f"Y_{r}_{m}_ci95"]
    rows = []
    for K in CAPACITIES:
        row, st = [K], {}
        for rule in RULES:
            cfg = cfg0.with_(C_H=K, RETENTION=rule)
            lam = calibrate(cfg, world, target)
            runs = run_many([(cfg.with_(LAM=lam), world, ORACLE, s) for s in range(N_SEEDS)])
            st[rule] = {m: agg([r[m] for r in runs]) for m in METRICS}
            for m in METRICS:
                row += [f"{x:.17g}" for x in st[rule][m]]
        rows.append(row)
        d = st["calu"]["SAT"][0] - st["lu"]["SAT"][0]
        s = float(np.hypot(st["calu"]["SAT"][1], st["lu"]["SAT"][1])) or 1e-12
        d2 = st["calu"]["SAT"][0] - st["lfu"]["SAT"][0]
        s2 = float(np.hypot(st["calu"]["SAT"][1], st["lfu"]["SAT"][1])) or 1e-12
        print(f"[{tag}] K={K:<3} " + " ".join(f"{r}={st[r]['SAT'][0]:.4f}" for r in RULES)
              + f"   CALU-LU={d:+.4f}({d/s:+.1f}s)  CALU-LFU={d2:+.4f}({d2/s2:+.1f}s)", flush=True)
    write_csv(f"forwarding/2026_1caching_retention_{tag}.csv", headers, rows)


def main():
    cfg = caching_suite()
    w_nom = make_world(cfg, np.random.default_rng(0))
    w_dec = decorrelated(w_nom)
    for name, w in (("nominal", w_nom), ("decorrelated", w_dec)):
        print(f"{name:13s} spearman(rho, n) = {stats.spearmanr(w.RHO, w.N_LINK).statistic:+.3f}",
              flush=True)

    target = float(np.mean([
        run_simulation(cfg.with_(C_H=6, RETENTION="lu", LAM=FIXED_LAM), w_dec, ORACLE, seed=s)["mean_energy"]
        for s in range(5)]))
    print(f"\n=== link quality decorrelated from demand, matched at {target:.3f} probes/slot ===",
          flush=True)
    sweep(cfg, w_dec, target, "decorrelated")


if __name__ == "__main__":
    main()
