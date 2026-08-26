"""Part 1: the three online estimators, each replacing an oracle value with
something computed purely from information a real router already observes.

Two traps are called out explicitly in the task and are the reason the tests
in tests/test_estimators.py exist:

  - d_hat must be estimated *per period* (Part 1.2), not per probe. A naive
    per-probe estimator silently converges to d_i * n_i, not d_i, because a
    single probe's success probability is the *product* -- only the
    period-level aggregate (probes drawn while one hidden state is held)
    identifies the two factors separately.
  - rho_hat must count every Interest, including ones aggregated onto an
    existing PIT entry (Part 1.3). Counting PIT insertions alone measures
    1-(1-gamma*p_c)^C, not rho_c = C*gamma*p_c -- an undercount of ~49% for
    the head item at the paper's nominal operating point.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np
from scipy.optimize import brentq, minimize


def belief_update(d: float, n: float) -> float:
    """Bayesian failure-conditioned belief update (Eq. 2): P(producer on | probe failed).

    Guards the degenerate d=1, n=1 case (0/0): with estimated, not oracle,
    d_hat/n_hat now able to land exactly on 1.0 (Change 2), this is reachable
    in practice, not just in principle. d=1,n=1 with an observed failure is a
    contradiction under the model (success would be certain); returning d
    unchanged is the least-surprising behavior rather than propagating a NaN.
    """
    denom = d * (1 - n) + (1 - d)
    if denom <= 0:
        return d
    return d * (1 - n) / denom


# --------------------------------------------------------------------------- #
# 1.1 Link quality n_hat
# --------------------------------------------------------------------------- #

def estimate_n_hat(n_true: np.ndarray, m: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Configuration-phase probing: each producer held awake (d forced to 1) for
    m Bernoulli(n_i) trials. n_hat[i] = successes_i / m; sd(n_hat) = sqrt(n(1-n)/m)."""
    successes = rng.binomial(m, n_true)
    n_hat = successes / m
    return n_hat, successes


# --------------------------------------------------------------------------- #
# 1.2 Availability d_hat
# --------------------------------------------------------------------------- #

class DHatEstimator:
    """Online, per-period method-of-moments estimator of availability d_i.

    For each period r in which M probes were spent on producer i, and Z=1 iff
    any of those M probes was answered: E[Z] = d_i * (1 - (1-n_i)^M) = d_i * q.
    So d_hat = mean(Z) / mean(q_hat(M)), aggregated across periods.

    Method chosen: accumulate sum(Z) and sum(q_hat(M)) across periods and take
    the ratio sum(Z)/sum(q_hat), rather than bucketing periods by M and pooling
    per-bucket estimates weighted by count. This is the simpler of the two
    valid constructions the spec allows, and is checked empirically against
    the bucketed alternative in tests/test_estimators.py.

    A "period" here is the real T_D-aligned calendar period (world.PERIOD_ON,
    engine.py's _ensure_period_state -- Change 1's root-defect fix): the
    router looks up the true hidden state fresh at every probe, and belief /
    the M-so-far count persist across episode boundaries within one period,
    resetting only at a genuine period transition -- exactly the "drawn once
    per period and held" structure this estimator requires. (Pre-Change-1,
    this class was fed a period defined as one episode's own draw, which was
    itself the root defect being fixed -- kept only as a historical note,
    not the current behavior.)
    """

    def __init__(self, n_producers: int, n_hat: np.ndarray, q_hat_floor: float = 0.05, prior: float = 0.5):
        self.n_hat = n_hat
        self.q_hat_floor = q_hat_floor
        self.prior = prior
        self.sum_Z = np.zeros(n_producers)
        self.sum_q = np.zeros(n_producers)
        self.n_periods = np.zeros(n_producers, dtype=int)
        self.fallback_events = 0

    def observe_period(self, c: int, Z: int, M: int) -> None:
        if M <= 0:
            return  # a period with zero probes carries no information
        q_hat = 1.0 - (1.0 - self.n_hat[c]) ** M
        if q_hat < self.q_hat_floor:
            self.fallback_events += 1
            return  # too noisy to fold in -- effectively falls back to the prior for this observation
        self.sum_Z[c] += Z
        self.sum_q[c] += q_hat
        self.n_periods[c] += 1

    def d_hat(self, c: int) -> float:
        if self.sum_q[c] <= 0:
            return self.prior
        return float(np.clip(self.sum_Z[c] / self.sum_q[c], 0.0, 1.0))

    def d_hat_all(self) -> np.ndarray:
        out = np.full(len(self.sum_q), self.prior)
        has_data = self.sum_q > 0
        out[has_data] = np.clip(self.sum_Z[has_data] / self.sum_q[has_data], 0.0, 1.0)
        return out


def d_hat_bucketed(records, n_hat: np.ndarray, q_hat_floor: float = 0.05) -> dict[int, float | None]:
    """Alternative construction used only to cross-check DHatEstimator empirically
    (tests/test_estimators.py): bucket periods by M, compute a per-bucket ratio
    estimate, then pool weighted by bucket count. `records` is an iterable of
    (c, M, Z) tuples, one per observed period."""
    buckets: dict[int, dict[int, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for c, M, Z in records:
        if M <= 0:
            continue
        bucket = buckets[c][M]
        bucket[0] += Z
        bucket[1] += 1

    out: dict[int, float | None] = {}
    for c, by_m in buckets.items():
        num = den = 0.0
        for M, (sumZ, count) in by_m.items():
            q_hat = 1.0 - (1.0 - n_hat[c]) ** M
            if q_hat < q_hat_floor:
                continue
            zbar = sumZ / count
            num += count * zbar
            den += count * q_hat
        out[c] = float(np.clip(num / den, 0.0, 1.0)) if den > 0 else None
    return out


# --------------------------------------------------------------------------- #
# 1.3 Popularity rho_hat
# --------------------------------------------------------------------------- #

class RhoHatEstimator:
    """Dual-counter popularity estimator.

    interests_all[c]  -- every Interest for c, including ones PIT-aggregated
                          onto an existing pending fetch (unbiased for rho_c).
    pit_insertions[c] -- only Interests that created a *new* PIT entry this
                          slot (biased: measures 1-(1-gamma*p_c)^C at the
                          per-slot level, undercounting rho_c by the
                          aggregation factor m_c -- see Experiment E3).

    RHO_WINDOW=0 (default): growing window, i.e. plain cumulative mean --
    matches the consistency proof (rho_hat -> rho_c as elapsed -> infinity).
    RHO_WINDOW>0: EWMA with that effective window (alpha=2/(window+1)), so
    the estimator can track non-stationary demand.
    """

    def __init__(self, n_contents: int, window: int = 0):
        self.window = window
        self.interests_all = np.zeros(n_contents)
        self.pit_insertions = np.zeros(n_contents)
        self.elapsed = 0
        self._ewma_all = np.zeros(n_contents)
        self._ewma_ins = np.zeros(n_contents)
        self._alpha = 2.0 / (window + 1) if window > 0 else None

    def observe_slot(self, arrivals_by_c: dict[int, int], new_episode_started: set[int]) -> None:
        self.elapsed += 1
        if self.window <= 0:
            for c, n in arrivals_by_c.items():
                self.interests_all[c] += n
            for c in new_episode_started:
                self.pit_insertions[c] += 1
        else:
            a = self._alpha
            self._ewma_all *= (1 - a)
            self._ewma_ins *= (1 - a)
            for c, n in arrivals_by_c.items():
                self._ewma_all[c] += a * n
            for c in new_episode_started:
                self._ewma_ins[c] += a * 1.0

    def rho_hat(self, counting: str = "correct") -> np.ndarray:
        if self.window <= 0:
            elapsed = max(self.elapsed, 1)
            counts = self.interests_all if counting == "correct" else self.pit_insertions
            return counts / elapsed
        return self._ewma_all if counting == "correct" else self._ewma_ins

    def p_hat(self, counting: str = "correct") -> np.ndarray:
        r = self.rho_hat(counting)
        total = r.sum()
        return r / total if total > 0 else np.full(len(r), 1.0 / len(r))


# --------------------------------------------------------------------------- #
# Change 2: joint (d_i, n_i) estimation from ordinary run-time probe outcomes.
#
# Within one period the producer is awake w.p. d_i and held; conditional on
# that, each probe succeeds independently w.p. n_i. The position of the first
# success among M probes that period is therefore zero-inflated geometric:
#
#   P(first success at probe k) = d * (1-n)^(k-1) * n,   k = 1..M
#   P(no success in M probes)   = (1-d) + d * (1-n)^M
#
# The geometric decay across k identifies n_i without reference to d_i; the
# zero-inflation then gives d_i. Records are (M, k) pairs, k=None on no
# success -- exactly what engine._record_period_learned produces once Change
# 1 makes M a genuine per-*period* (not per-episode) count.
#
# Identifiability guard: separate identification of (d, n) requires M>=2 for
# at least some periods. At M=1 there is no shape to observe -- only the
# product d*n is identified, and the likelihood has a ridge along d*n=const.
# This is deliberately NOT special-cased away inside the estimators below
# (tests/test_identifiability.py checks the ridge behavior directly); the
# guard that matters operationally is `has_M_ge_2`, used by Experiment E-ID
# (2026_1learning_identifiability.csv) and by SimState.M_ge_2_achieved to
# decide whether a producer's individual d_hat/n_hat should be trusted.
# --------------------------------------------------------------------------- #

def _zig_neg_log_lik(params: tuple[float, float], records: list[tuple[int, int | None]]) -> float:
    d, n = params
    if not (0.0 < d < 1.0) or not (0.0 < n < 1.0):
        return 1e12
    ll = 0.0
    for M, k in records:
        if k is not None:
            p = d * (1 - n) ** (k - 1) * n
        else:
            p = (1 - d) + d * (1 - n) ** M
        ll += np.log(max(p, 1e-300))
    return -ll


class JointMLEEstimator:
    """Estimator A: maximum likelihood on (M, k) records, jointly over (d, n).

    Multiple restarts (the surface is not convex -- a ridge along d*n=const
    when M=1-only records dominate a producer's history). Re-fit is lazy and
    cached, invalidated only when a new record arrives for that producer, so
    the optimization cost is paid once per period-transition, not per slot.
    """

    _RESTARTS = ((0.3, 0.3), (0.7, 0.3), (0.3, 0.7), (0.6, 0.6), (0.5, 0.9))

    def __init__(self, n_producers: int, d_prior: float = 0.5, n_prior: float = 0.5):
        self.n_producers = n_producers
        self.d_prior = d_prior
        self.n_prior = n_prior
        self.records: dict[int, list[tuple[int, int | None]]] = defaultdict(list)
        self._cache: dict[int, tuple[float, float]] = {}
        self.n_hat = np.full(n_producers, n_prior)  # kept in sync for the engine's n_arr usage

    def observe_period(self, c: int, M: int, k: int | None) -> None:
        if M <= 0:
            return
        self.records[c].append((M, k))
        self._cache.pop(c, None)

    def has_M_ge_2(self, c: int) -> bool:
        return any(M >= 2 for M, _ in self.records.get(c, ()))

    def _fit(self, c: int) -> tuple[float, float]:
        recs = self.records.get(c)
        if not recs:
            return self.d_prior, self.n_prior
        best = None
        for d0, n0 in self._RESTARTS:
            res = minimize(_zig_neg_log_lik, x0=[d0, n0], args=(recs,),
                            method="L-BFGS-B", bounds=[(1e-4, 1 - 1e-4), (1e-4, 1 - 1e-4)])
            if best is None or res.fun < best.fun:
                best = res
        return float(best.x[0]), float(best.x[1])

    def _ensure_fit(self, c: int) -> tuple[float, float]:
        if c not in self._cache:
            d, n = self._fit(c)
            self._cache[c] = (d, n)
            self.n_hat[c] = n
        return self._cache[c]

    def d_hat(self, c: int) -> float:
        return self._ensure_fit(c)[0]

    def n_hat_for(self, c: int) -> float:
        return self._ensure_fit(c)[1]

    def d_hat_all(self) -> np.ndarray:
        return np.array([self.d_hat(c) for c in range(self.n_producers)])


class JointMomentsEstimator:
    """Estimator B: method of moments across two distinct M values.

    P(success | M) = d*(1 - (1-n)^M). Two distinct M give two equations in
    two unknowns; the ratio p(M1)/p(M2) depends on n alone (d cancels), so n
    is recovered by 1-D root-finding and d follows in closed form. Needs at
    least `min_records_per_M` observed periods at two distinct M values for
    producer c; falls back to the prior otherwise (including whenever only
    M=1 has been observed -- exactly the identifiability guard).
    """

    def __init__(self, n_producers: int, d_prior: float = 0.5, n_prior: float = 0.5, min_records_per_M: int = 3):
        self.n_producers = n_producers
        self.d_prior = d_prior
        self.n_prior = n_prior
        self.min_records_per_M = min_records_per_M
        self.records: dict[int, list[tuple[int, int | None]]] = defaultdict(list)
        self._cache: dict[int, tuple[float, float]] = {}
        self.n_hat = np.full(n_producers, n_prior)

    def observe_period(self, c: int, M: int, k: int | None) -> None:
        if M <= 0:
            return
        self.records[c].append((M, k))
        self._cache.pop(c, None)

    def has_M_ge_2(self, c: int) -> bool:
        return any(M >= 2 for M, _ in self.records.get(c, ()))

    def _fit(self, c: int) -> tuple[float, float]:
        recs = self.records.get(c, [])
        by_M: dict[int, list[int]] = defaultdict(lambda: [0, 0])  # M -> [successes, count]
        for M, k in recs:
            by_M[M][1] += 1
            if k is not None:
                by_M[M][0] += 1

        candidates = sorted((M, s / n) for M, (s, n) in by_M.items() if n >= self.min_records_per_M)
        if len(candidates) < 2:
            return self.d_prior, self.n_prior
        M1, p1 = candidates[0]
        M2, p2 = candidates[-1]  # smallest and largest observed M -- best conditioning
        if M1 == M2 or p1 <= 0 or p2 <= 0:
            return self.d_prior, self.n_prior

        ratio = p1 / p2

        def f(n: float) -> float:
            q1 = 1 - (1 - n) ** M1
            q2 = 1 - (1 - n) ** M2
            return q1 / q2 - ratio

        try:
            n_hat = brentq(f, 1e-6, 1 - 1e-6)
        except ValueError:
            return self.d_prior, self.n_prior
        q1 = 1 - (1 - n_hat) ** M1
        d_hat = float(np.clip(p1 / q1, 0.0, 1.0)) if q1 > 0 else self.d_prior
        return d_hat, float(n_hat)

    def _ensure_fit(self, c: int) -> tuple[float, float]:
        if c not in self._cache:
            d, n = self._fit(c)
            self._cache[c] = (d, n)
            self.n_hat[c] = n
        return self._cache[c]

    def d_hat(self, c: int) -> float:
        return self._ensure_fit(c)[0]

    def n_hat_for(self, c: int) -> float:
        return self._ensure_fit(c)[1]

    def d_hat_all(self) -> np.ndarray:
        return np.array([self.d_hat(c) for c in range(self.n_producers)])


class PostSuccessNHatEstimator:
    """Estimator C (recommended primary route): n_i from probes made *after*
    a period's first success. Change 1's Assumption-3 fix guarantees these are
    clean Bernoulli(n_i) trials -- the producer is provably awake for the rest
    of the period, so d_i uncertainty is already resolved. These probes arise
    naturally from re-acquisition after a cache eviction within the same
    period; this is a configuration phase obtained for free at run time,
    rather than a dedicated held-awake CONFIG_PROBES phase (Change 2).

    n_hat is a simple running Bernoulli mean per producer, exposed as a
    mutable array (`self.n_hat`) so a DHatEstimator constructed with it as its
    `n_hat` argument sees updates in place (same object, not a copy) without
    any extra plumbing -- this is exactly how N_D_ESTIMATOR="postsuccess"
    feeds the *existing* DHatEstimator machinery in engine.py.
    """

    def __init__(self, n_producers: int, prior: float = 0.5):
        self.prior = prior
        self.n_hat = np.full(n_producers, prior)
        self.successes = np.zeros(n_producers)
        self.trials = np.zeros(n_producers)

    def observe(self, c: int, success: bool) -> None:
        self.trials[c] += 1
        if success:
            self.successes[c] += 1
        self.n_hat[c] = self.successes[c] / self.trials[c]
