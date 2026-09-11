"""R39 -- numerical indexability and the Whittle index for the per-item chain.

Referee M6: "if the restless-bandit framing is retained, at least a numerical
indexability check for the per-item subproblem at small N should be attempted;
if it cannot be, consider dropping the framing entirely."

This attempts it. The per-item subproblem is small enough to solve exactly by
backward induction, so nothing here is approximate:

  state    (m, tau)  -- m failed probes so far this duty-cycle period, tau slots
                       left in it. The belief after m failures is Eq. (2)
                       applied m times to d_i, so m indexes the belief exactly.
  active   pay e_bar, succeed w.p. d^(m) n_i, collect rho_c * tau and absorb;
           on failure move to (m+1, tau-1).
  passive  collect the subsidy lam, move to (m, tau-1) with the belief
           unchanged -- not probing is not informative.

  V_lam(m, tau) = max( -e_bar + p R(tau) + (1-p) V_lam(m+1, tau-1),
                        lam + V_lam(m, tau-1) ),      V_lam(., 0) = 0.

The Whittle index of a state is the subsidy at which the two actions are
indifferent. Indexability is the requirement that the passive set grows
monotonically as the subsidy rises; it is checked here state by state rather
than assumed, and a violation is reported rather than smoothed over.

The deployed rule (10) is myopic: it probes when rho_c d n R > lam e_bar, so
the price at which it is indifferent is lam_myopic = rho_c d^(m) n R(tau) / e_bar.
Comparing that against the Whittle index of the same state is exactly the
"how far is (10) from the index" question Section IV-B leaves open.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.estimators import belief_update

from .common import write_csv

T_D = 40
LAM_GRID = np.linspace(0.0, 60.0, 1201)      # subsidy grid for the indexability sweep
BISECT_ITERS = 60                            # for the index itself


def _beliefs(d0: float, n: float, m_max: int) -> np.ndarray:
    b = np.empty(m_max + 1)
    b[0] = d0
    for m in range(m_max):
        b[m + 1] = belief_update(b[m], n)
    return b


def solve(d0: float, n: float, rho: float, e_bar: float, lam: float, T: int = T_D):
    """Backward induction. Returns (V, passive_optimal) on the (m, tau) grid."""
    bel = _beliefs(d0, n, T)
    V = np.zeros((T + 1, T + 1))          # V[m, tau]
    passive = np.zeros((T + 1, T + 1), dtype=bool)
    for tau in range(1, T + 1):
        for m in range(T):
            p = bel[m] * n
            q_active = -e_bar + p * (rho * tau) + (1 - p) * V[m + 1, tau - 1]
            q_passive = lam + V[m, tau - 1]
            if q_passive >= q_active:
                passive[m, tau] = True
                V[m, tau] = q_passive
            else:
                V[m, tau] = q_active
    return V, passive


def whittle_index(d0: float, n: float, rho: float, e_bar: float, m: int, tau: int) -> float:
    """Subsidy at which state (m, tau) is indifferent, by bisection."""
    lo, hi = 0.0, 200.0
    for _ in range(BISECT_ITERS):
        mid = (lo + hi) / 2
        _, passive = solve(d0, n, rho, e_bar, mid)
        if passive[m, tau]:
            hi = mid            # already passive: index is lower
        else:
            lo = mid
    return (lo + hi) / 2


def check_indexability(d0: float, n: float, rho: float, e_bar: float):
    """Passive sets must be nested increasing in lam. Returns (ok, violations)."""
    prev = None
    violations = 0
    for lam in LAM_GRID:
        _, passive = solve(d0, n, rho, e_bar, lam)
        if prev is not None and not np.all(passive >= prev):
            violations += int(np.sum(prev & ~passive))
        prev = passive
    return violations == 0, violations


def main():
    cfg = forwarding_suite()
    e_bar = cfg.C_ENERGY
    rng = np.random.default_rng(0)

    # A spread of producers across the suite's own (d, n) ranges, plus the
    # corners, so the check is not carried by one convenient operating point.
    pts = [(cfg.D_LOW, cfg.N_LINK_LOW), (cfg.D_LOW, cfg.N_LINK_HIGH),
           (cfg.D_HIGH, cfg.N_LINK_LOW), (cfg.D_HIGH, cfg.N_LINK_HIGH),
           (0.6, 0.7), (0.45, 0.85), (0.75, 0.6)]
    rhos = [0.05, 0.2, 0.5]

    print("indexability check (nested passive sets over a 1201-point subsidy grid)")
    rows_idx, all_ok = [], True
    for d0, n in pts:
        for rho in rhos:
            ok, viol = check_indexability(d0, n, rho, e_bar)
            all_ok &= ok
            rows_idx.append([d0, n, rho, int(ok), viol])
            print(f"  d={d0:.2f} n={n:.2f} rho={rho:.2f}  ->  "
                  f"{'INDEXABLE' if ok else f'VIOLATIONS: {viol}'}")
    print(f"\nall configurations indexable: {all_ok}")

    # (10) against the index, over states the policy actually visits
    print(f"\n{'d':>5} {'n':>5} {'rho':>5} {'m':>3} {'tau':>4} {'whittle':>9} "
          f"{'myopic (10)':>12} {'ratio':>7}")
    rows_cmp = []
    for d0, n in pts:
        for rho in rhos:
            bel = _beliefs(d0, n, T_D)
            for m in (0, 1, 3, 6):
                for tau in (5, 20, 40):
                    wi = whittle_index(d0, n, rho, e_bar, m, tau)
                    myopic = rho * bel[m] * n * tau / e_bar
                    ratio = myopic / wi if wi > 1e-9 else float("nan")
                    rows_cmp.append([d0, n, rho, m, tau, wi, myopic, ratio])
                    if rho == 0.2 and m in (0, 3):
                        print(f"{d0:>5.2f} {n:>5.2f} {rho:>5.2f} {m:>3} {tau:>4} "
                              f"{wi:>9.4f} {myopic:>12.4f} {ratio:>7.3f}")

    r = np.array([x[7] for x in rows_cmp], dtype=float)
    r = r[np.isfinite(r)]
    print(f"\nmyopic/Whittle ratio over {len(r)} states: "
          f"median {np.median(r):.3f}, mean {r.mean():.3f}, "
          f"range [{r.min():.3f}, {r.max():.3f}]")
    print(f"states where (10) over-prices the probe (ratio>1): {100*(r>1).mean():.1f}%")

    write_csv("forwarding/2026_1forwarding_indexability.csv",
              ["X_d", "X_n", "X_rho", "Y_indexable", "Y_violations"], rows_idx)
    write_csv("forwarding/2026_1forwarding_whittle.csv",
              ["X_d", "X_n", "X_rho", "X_m", "X_tau", "Y_whittle", "Y_myopic", "Y_ratio"], rows_cmp)


if __name__ == "__main__":
    main()
