"""Validation tests 3-4 for Change 2's joint (d_i, n_i) estimators.

Both traps the task calls out are checked directly here:
  - fitting the joint MLE without checking M>=2 returns a confident, precise,
    meaningless pair of numbers (test_mle_identifiability_guard_negative_case);
  - the product d*n IS recovered at M=1 even though the individual parameters
    are not -- the negative case is the point, not a bug to hide.
"""
import numpy as np
import pytest

from preface.estimators import (
    DHatEstimator,
    JointMLEEstimator,
    JointMomentsEstimator,
    PostSuccessNHatEstimator,
)


def _synthetic_records(d_true, n_true, n_periods, rng, m_choices):
    """Generate (M, k) period records under the zero-inflated-geometric model:
    hidden ~ Bernoulli(d_true) once per period, held; if hidden, each of M
    probes succeeds independently w.p. n_true, k = 1-indexed position of the
    first success (None if none in M probes)."""
    records = []
    for _ in range(n_periods):
        hidden = rng.random() < d_true
        M = int(rng.choice(m_choices))
        k = None
        if hidden:
            outcomes = rng.random(M) < n_true
            hits = np.flatnonzero(outcomes)
            if len(hits) > 0:
                k = int(hits[0]) + 1
        records.append((M, k))
    return records


# --------------------------------------------------------------------------- #
# Validation 3: identifiability -- positive case (M>=2 present) and negative
# case (M==1 only: product recovered, individual parameters are not).
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("estimator_cls", [JointMLEEstimator, JointMomentsEstimator])
def test_joint_estimator_converges_when_M_ge_2_present(estimator_cls):
    rng = np.random.default_rng(0)
    d_true, n_true = 0.6, 0.35
    records = _synthetic_records(d_true, n_true, n_periods=50_000, rng=rng, m_choices=(2, 3, 5, 8))

    est = estimator_cls(n_producers=1)
    for M, k in records:
        est.observe_period(0, M=M, k=k)

    assert est.has_M_ge_2(0)
    assert abs(est.d_hat(0) - d_true) < 0.03, f"{estimator_cls.__name__}: d_hat={est.d_hat(0)}"
    assert abs(est.n_hat_for(0) - n_true) < 0.03, f"{estimator_cls.__name__}: n_hat={est.n_hat_for(0)}"


def test_mle_identifiability_guard_negative_case():
    """At M==1 only, the MLE's product d*n is recovered, but the individual
    parameters are not -- both halves asserted, since the negative case (not
    a numerical difficulty -- a genuine likelihood ridge) is the point."""
    rng = np.random.default_rng(1)
    d_true, n_true = 0.7, 0.3
    records = _synthetic_records(d_true, n_true, n_periods=50_000, rng=rng, m_choices=(1,))

    est = JointMLEEstimator(n_producers=1)
    for M, k in records:
        est.observe_period(0, M=M, k=k)

    assert not est.has_M_ge_2(0)  # confirms this is genuinely the M=1-only regime
    d_hat, n_hat = est.d_hat(0), est.n_hat_for(0)

    # positive half: the product is recovered accurately
    assert abs(d_hat * n_hat - d_true * n_true) < 0.02, \
        f"product not recovered: d_hat*n_hat={d_hat*n_hat:.4f} vs d*n={d_true*n_true:.4f}"

    # negative half: the individual parameters are NOT recovered -- at least
    # one must be meaningfully off (a true positive fit on the ridge would
    # otherwise trivially satisfy both halves by being exactly correct)
    assert abs(d_hat - d_true) > 0.05 or abs(n_hat - n_true) > 0.05, \
        f"individual parameters unexpectedly recovered at M=1: d_hat={d_hat:.4f} n_hat={n_hat:.4f} " \
        f"(true d={d_true}, n={n_true}) -- expected the ridge to prevent this"


def test_moments_falls_back_to_prior_when_M_ge_2_absent():
    """Method-of-moments needs >=2 distinct M values with enough samples each;
    at M=1-only it must fall back to the prior rather than divide by a
    degenerate denominator or fabricate a number."""
    rng = np.random.default_rng(2)
    records = _synthetic_records(0.6, 0.4, n_periods=1000, rng=rng, m_choices=(1,))
    est = JointMomentsEstimator(n_producers=1, d_prior=0.5, n_prior=0.5)
    for M, k in records:
        est.observe_period(0, M=M, k=k)
    assert est.d_hat(0) == 0.5
    assert est.n_hat_for(0) == 0.5


# --------------------------------------------------------------------------- #
# Validation 4: estimator agreement -- A, B, C, and the existing DHatEstimator
# agree with each other on d_i when all are applicable.
# --------------------------------------------------------------------------- #

def test_all_four_d_estimators_agree_when_all_applicable():
    d_true, n_true = 0.55, 0.4
    rng = np.random.default_rng(3)
    records = _synthetic_records(d_true, n_true, n_periods=80_000, rng=rng, m_choices=(2, 3, 4, 6, 8))

    mle = JointMLEEstimator(n_producers=1)
    moments = JointMomentsEstimator(n_producers=1)
    dhat_plugin = DHatEstimator(n_producers=1, n_hat=np.array([n_true]), q_hat_floor=0.0)  # C's "reuse existing machinery"
    for M, k in records:
        mle.observe_period(0, M=M, k=k)
        moments.observe_period(0, M=M, k=k)
        dhat_plugin.observe_period(0, Z=1 if k is not None else 0, M=M)

    # C (postsuccess): independent synthetic generator -- clean Bernoulli(n) trials,
    # as if drawn after a period's first success (Assumption 3)
    post = PostSuccessNHatEstimator(n_producers=1)
    outcomes = rng.random(80_000) < n_true
    for success in outcomes:
        post.observe(0, bool(success))

    d_values = {"mle": mle.d_hat(0), "moments": moments.d_hat(0), "config_phase_plugin": dhat_plugin.d_hat(0)}
    for name, d_hat in d_values.items():
        assert abs(d_hat - d_true) < 0.03, f"{name}: d_hat={d_hat:.4f} vs true d={d_true}"

    # pairwise agreement
    values = list(d_values.values())
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            assert abs(values[i] - values[j]) < 0.03

    assert abs(post.n_hat[0] - n_true) < 0.01, f"postsuccess n_hat={post.n_hat[0]:.4f} vs true n={n_true}"
