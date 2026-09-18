"""R33 -- is the s=0 isolating experiment an artefact of the link placement?

R30 removes the popularity signal (s=0) so that link quality is the only thing
separating items, and reports CALU ahead of LU. Because `caching_suite` lays
N_LINK out as two index-ordered ramps rather than drawing it, a referee can
reasonably ask whether that result measures the exponent or the layout.

At s=0 it should not be able to measure the layout. Every item has the same
rho_c, so contents are exchangeable and reassigning link qualities among them is
a relabelling: no aggregate metric can move by more than noise.

Three things this has to get right, all of which a first version got wrong:

  * lambda is held FIXED across mappings, calibrated once per (capacity, rule) on
    the deterministic world. Recalibrating per mapping lets the price absorb a
    real difference in the layout and hide it -- adaptive compensation in exactly
    the comparison being tested.
  * the energy target is computed ONCE, on the deterministic world, for the same
    reason. Per-mapping targets differ by ~0.8% here, which is large next to the
    ~0.001 effects being resolved.
  * the statistics are PAIRED. Both mappings run the same seeds, so the arrival
    and channel streams are common random numbers; an unpaired standard error
    overstates the variance of the difference and makes a null easier to accept,
    which is the wrong bias for a control whose conclusion is "no effect".

Several independent permutations are run, so the claim does not rest on one draw.
"""
from __future__ import annotations

import numpy as np

from preface.config import caching_suite
from preface.engine import ORACLE, run_simulation
from preface.world import World, make_world

from .common import write_csv
from .common_rev import run_many

N_SEEDS = 20
CAPACITIES = [2, 6, 10]
RULES = ["lru", "lfu", "lu", "calu"]
N_PERMS = 4
PERM_SEEDS = [17, 18, 19, 20]      # 17 matches run_r25_calu_confound.decorrelated
FIXED_LAM = 0.005


def calibrate(cfg, world, target, lo=0.0, hi=2.0, iters=30, seed=0):
    for _ in range(iters):
        mid = (lo + hi) / 2
        if run_simulation(cfg.with_(LAM=mid), world, ORACLE, seed=seed)["mean_energy"] > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def permuted(world, seed):
    """Same link qualities, reassigned to producers at random."""
    rng = np.random.default_rng(seed)
    return World(D_TRUE=world.D_TRUE, N_LINK=rng.permutation(world.N_LINK),
                 p_pop=world.p_pop, RHO=world.RHO, OFFSET=world.OFFSET,
                 PERIOD_ON=world.PERIOD_ON)


def paired(a, b):
    """mean and t of the per-seed difference a - b (common random numbers)."""
    d = np.asarray(a, float) - np.asarray(b, float)
    sd = d.std(ddof=1)
    t = float(d.mean() / (sd / np.sqrt(len(d)))) if sd > 0 else 0.0
    return float(d.mean()), t


def main():
    cfg0 = caching_suite().with_(S=0.0)
    w_det = make_world(cfg0, np.random.default_rng(0))
    worlds = [("deterministic", w_det)] + [
        (f"perm{s}", permuted(w_det, s)) for s in PERM_SEEDS]

    assert np.allclose(w_det.RHO, w_det.RHO[0]), "s=0 must give a constant rho"
    for name, w in worlds[1:]:
        assert np.array_equal(np.sort(w.N_LINK), np.sort(w_det.N_LINK)), \
            f"{name} must preserve the marginal distribution of n_i"
        assert not np.array_equal(w.N_LINK, w_det.N_LINK), f"{name} must actually reassign"
    print(f"s=0: rho constant at {w_det.RHO[0]:.4f}; n_i in "
          f"[{w_det.N_LINK.min():.3f},{w_det.N_LINK.max():.3f}]; "
          f"{len(worlds)-1} permutations, marginal identical in all\n", flush=True)

    headers = ["X_cache_capacity", "rule", "lambda", "Y_deterministic_SAT"]
    for name, _ in worlds[1:]:
        headers += [f"Y_{name}_SAT", f"D_{name}_SAT", f"T_{name}_SAT"]
    rows = []
    worst_d, worst_t = 0.0, 0.0

    for K in CAPACITIES:
        # one target, from the deterministic world, shared by every mapping
        target = float(np.mean([
            run_simulation(cfg0.with_(C_H=K, RETENTION="lu", LAM=FIXED_LAM), w_det, ORACLE,
                           seed=s)["mean_energy"] for s in range(3)]))
        for rule in RULES:
            cfg = cfg0.with_(C_H=K, RETENTION=rule)
            lam = calibrate(cfg, w_det, target)          # calibrated once, on the det. world
            per_world = {}
            for name, w in worlds:
                runs = run_many([(cfg.with_(LAM=lam), w, ORACLE, s) for s in range(N_SEEDS)])
                per_world[name] = [r["SAT"] for r in runs]
            base = per_world["deterministic"]
            row = [K, rule, f"{lam:.17g}", f"{np.mean(base):.17g}"]
            parts = []
            for name, _ in worlds[1:]:
                d, t = paired(per_world[name], base)
                worst_d, worst_t = max(worst_d, abs(d)), max(worst_t, abs(t))
                row += [f"{np.mean(per_world[name]):.17g}", f"{d:.17g}", f"{t:.17g}"]
                parts.append(f"{d:+.4f}({t:+.1f}t)")
            rows.append(row)
            print(f"K={K:<3} {rule:<5} lam={lam:.4f}  det={np.mean(base):.4f}  "
                  + "  ".join(parts), flush=True)
        print(flush=True)

    print(f"largest |paired mean difference| = {worst_d:.4f}")
    print(f"largest |paired t|               = {worst_t:.2f}   "
          f"(n={N_SEEDS}, two-sided 5% critical value 2.09)")
    write_csv("forwarding/2026_1caching_isolated_mapping.csv", headers, rows)


if __name__ == "__main__":
    main()
