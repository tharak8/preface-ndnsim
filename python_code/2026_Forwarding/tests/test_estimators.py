"""Unit tests for Part 1's three estimators. Written first, per the task's own
priority: the two traps below (per-probe d_hat, PIT-insertion rho_hat) produce
plausible-looking but wrong output, and these tests are what catch them.
"""
import numpy as np
import pytest

from preface.estimators import (
    DHatEstimator,
    RhoHatEstimator,
    belief_update,
    d_hat_bucketed,
    estimate_n_hat,
)


# --------------------------------------------------------------------------- #
# 1.1 n_hat
# --------------------------------------------------------------------------- #

def test_n_hat_converges_within_3_standard_errors():
    rng = np.random.default_rng(0)
    n_true = np.array([0.1, 0.3, 0.5, 0.7, 0.9, 0.95])
    m = 5000
    n_hat, _ = estimate_n_hat(n_true, m, rng)
    sd = np.sqrt(n_true * (1 - n_true) / m)
    assert np.all(np.abs(n_hat - n_true) < 3 * sd)


def test_n_hat_matches_predicted_sd_at_scale():
    # aggregate over many independent producers at the same n to check the
    # *empirical* sd of n_hat tracks sqrt(n(1-n)/m), not just a single draw
    rng = np.random.default_rng(1)
    n_true_scalar = 0.4
    m = 200
    n_true = np.full(2000, n_true_scalar)
    n_hat, _ = estimate_n_hat(n_true, m, rng)
    empirical_sd = n_hat.std()
    predicted_sd = np.sqrt(n_true_scalar * (1 - n_true_scalar) / m)
    assert abs(empirical_sd - predicted_sd) / predicted_sd < 0.15


# --------------------------------------------------------------------------- #
# 1.2 d_hat -- the per-period vs. per-probe trap
# --------------------------------------------------------------------------- #

def _simulate_periods(d_true, n_true, n_periods, rng, m_choices=(1, 2, 3, 5, 8)):
    """Synthetic ground-truth periods: each period draws a fresh hidden state
    ~Bernoulli(d_true), spends M probes (M drawn from m_choices, mimicking the
    policy choosing variable M per period), each an independent Bernoulli(n_true)
    trial while hidden=1. Returns a list of (M, Z) tuples plus the naive
    per-probe (successes, total_probes) counts for the trap comparison."""
    records = []
    naive_successes = 0
    naive_probes = 0
    for _ in range(n_periods):
        hidden = rng.random() < d_true
        M = int(rng.choice(m_choices))
        successes_this_period = 0
        if hidden:
            outcomes = rng.random(M) < n_true
            successes_this_period = int(outcomes.sum())
        Z = 1 if successes_this_period > 0 else 0
        records.append((M, Z))
        naive_successes += successes_this_period
        naive_probes += M
    return records, naive_successes, naive_probes


def test_d_hat_converges_to_d_not_to_d_times_n():
    """The trap: a per-probe estimator (successes/probes) converges to d*n, not
    d. The period-level estimator must converge to d itself."""
    rng = np.random.default_rng(42)
    d_true, n_true = 0.6, 0.4
    n_hat_arr = np.array([n_true])  # perfect n_hat, isolates the d_hat mechanism
    est = DHatEstimator(n_producers=1, n_hat=n_hat_arr, q_hat_floor=0.0)

    records, naive_successes, naive_probes = _simulate_periods(d_true, n_true, n_periods=200_000, rng=rng)
    for M, Z in records:
        est.observe_period(0, Z, M)

    d_hat = est.d_hat(0)
    naive_per_probe = naive_successes / naive_probes

    # period-level estimator recovers d_true...
    assert abs(d_hat - d_true) < 0.01
    # ...while the naive per-probe estimator sits near d*n, well away from d_true,
    # and closer to d*n than to d_true -- demonstrating the trap the spec warns about.
    assert abs(naive_per_probe - d_true * n_true) < 0.02
    assert abs(naive_per_probe - d_true) > 0.15


def test_d_hat_converges_within_predicted_sd():
    rng = np.random.default_rng(7)
    d_true, n_true = 0.35, 0.5
    M = 4
    q = 1 - (1 - n_true) ** M
    R = 20_000
    est = DHatEstimator(n_producers=1, n_hat=np.array([n_true]))
    for _ in range(R):
        hidden = rng.random() < d_true
        Z = 1 if (hidden and (rng.random(M) < n_true).any()) else 0
        est.observe_period(0, Z, M)

    predicted_sd = np.sqrt(d_true * q * (1 - d_true * q)) / (q * np.sqrt(R))
    assert abs(est.d_hat(0) - d_true) < 4 * predicted_sd  # 4 SD: single realization, generous but not vacuous


def test_d_hat_clamped_to_unit_interval():
    est = DHatEstimator(n_producers=1, n_hat=np.array([0.9]), q_hat_floor=0.0)
    # pathological: Z=1 far more than q_hat allows should still clamp to 1.0, not overshoot
    for _ in range(50):
        est.observe_period(0, Z=1, M=1)
    assert 0.0 <= est.d_hat(0) <= 1.0


def test_d_hat_low_q_falls_back_to_prior_and_is_logged():
    n_hat_arr = np.array([0.001])  # tiny n -> q_hat = 1-(1-n)^M stays under the floor for small M
    est = DHatEstimator(n_producers=1, n_hat=n_hat_arr, q_hat_floor=0.05, prior=0.5)
    est.observe_period(0, Z=0, M=1)  # q_hat = 0.001, well under the 0.05 floor
    assert est.fallback_events == 1
    assert est.d_hat(0) == 0.5  # untouched accumulator -> prior


def test_d_hat_ratio_matches_bucketed():
    """Cross-check required by the spec: verify the chosen ratio-of-sums
    construction empirically against the bucket-by-M/pooled alternative."""
    rng = np.random.default_rng(123)
    d_true, n_true = 0.55, 0.3
    n_hat_arr = np.array([n_true])
    records, _, _ = _simulate_periods(d_true, n_true, n_periods=100_000, rng=rng)

    est = DHatEstimator(n_producers=1, n_hat=n_hat_arr, q_hat_floor=0.0)
    for M, Z in records:
        est.observe_period(0, Z, M)

    bucketed = d_hat_bucketed([(0, M, Z) for M, Z in records], n_hat_arr, q_hat_floor=0.0)

    assert bucketed[0] is not None
    assert abs(est.d_hat(0) - bucketed[0]) < 0.01  # both should sit close to each other and to d_true
    assert abs(est.d_hat(0) - d_true) < 0.01
    assert abs(bucketed[0] - d_true) < 0.01


def test_belief_update_monotone_nonincreasing_along_failure_run():
    rng = np.random.default_rng(0)
    d, n = 0.8, rng.uniform(0.1, 0.9)
    prev = d
    for _ in range(50):
        d = belief_update(d, n)
        assert d <= prev + 1e-12
        prev = d


# --------------------------------------------------------------------------- #
# 1.3 rho_hat -- the PIT-insertion-counting trap
# --------------------------------------------------------------------------- #

def test_pit_insertion_undercounts_by_aggregation_factor():
    """pit_insertions / interests_all -> 1/m_c per content, where
    m_c = rho_c / (1-(1-gamma*p_c)^C). Single-slot PIT model (Experiment E3's
    isolated microbenchmark): a PIT entry's lifetime is one slot, so every
    slot with >=1 arrival is exactly one insertion event, and multiple
    same-slot arrivals aggregate onto it."""
    rng = np.random.default_rng(0)
    C, gamma = 200, 0.05
    p_c = np.array([0.2, 0.05, 0.01, 0.002])  # a spread of popularities
    rho_c = C * gamma * p_c

    est = RhoHatEstimator(n_contents=len(p_c))
    T = 2_000_000
    for _ in range(T):
        arrivals = rng.binomial(C, gamma * p_c)
        arrivals_by_c = {c: int(a) for c, a in enumerate(arrivals) if a > 0}
        new_episode = set(arrivals_by_c.keys())  # single-slot PIT model
        est.observe_slot(arrivals_by_c, new_episode)

    m_c_predicted = rho_c / (1 - (1 - gamma * p_c) ** C)
    ratio = est.pit_insertions / est.interests_all  # -> 1/m_c
    predicted_ratio = 1.0 / m_c_predicted

    assert np.allclose(ratio, predicted_ratio, atol=2e-3)


def test_rho_hat_correct_counting_recovers_true_rate():
    rng = np.random.default_rng(1)
    C, gamma = 200, 0.05
    p_c = np.array([0.3, 0.1, 0.02])
    rho_c = C * gamma * p_c

    est = RhoHatEstimator(n_contents=len(p_c))
    T = 500_000
    for _ in range(T):
        arrivals = rng.binomial(C, gamma * p_c)
        arrivals_by_c = {c: int(a) for c, a in enumerate(arrivals) if a > 0}
        est.observe_slot(arrivals_by_c, set())  # PIT bookkeeping irrelevant to the correct counter

    rho_hat = est.rho_hat("correct")
    sd = np.sqrt(rho_c * (1 - gamma * p_c) / T)  # Part 2's E1 predicted sd, at this T
    assert np.all(np.abs(rho_hat - rho_c) < 5 * sd)


def test_rho_hat_insertion_counting_undercounts_head_item():
    """The biased counter is not dead code: confirm it systematically undercounts,
    with the largest relative bias on the most popular (head) item -- what
    Experiment E3 reports as a paper result."""
    rng = np.random.default_rng(2)
    C, gamma = 200, 0.05
    p_c = np.array([0.25, 0.02])  # head vs. tail
    est = RhoHatEstimator(n_contents=len(p_c))
    T = 500_000
    for _ in range(T):
        arrivals = rng.binomial(C, gamma * p_c)
        arrivals_by_c = {c: int(a) for c, a in enumerate(arrivals) if a > 0}
        est.observe_slot(arrivals_by_c, set(arrivals_by_c.keys()))

    correct = est.rho_hat("correct")
    biased = est.rho_hat("insertion")
    assert np.all(biased < correct)  # undercounts everywhere
    rel_bias = (correct - biased) / correct
    assert rel_bias[0] > rel_bias[1]  # head item's undercount is worse than tail's
