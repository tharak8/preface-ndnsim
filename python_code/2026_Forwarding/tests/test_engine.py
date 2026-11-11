"""Engine-level unit tests: oracle-equivalence and determinism, as required by
the task's Part 4 minimum test list, plus the period-held-state / Assumption-3
validation tests added for the physics-fix audit (Change 1)."""
import numpy as np
import pytest

from preface.config import forwarding_suite
from preface.engine import LEARNED, ORACLE, period_index, run_simulation
from preface.world import make_world


def _small_cfg(**kw):
    # small/fast config for unit tests: short horizon, few producers
    kw.setdefault("N", 8)
    kw.setdefault("T_SLOTS", 500)
    return forwarding_suite(**kw)


class _TrueDHat:
    """Stands in for DHatEstimator, reporting ground truth d_i regardless of
    what n_hat it was constructed with."""

    def __init__(self, d_true):
        self.d_true = d_true
        self.fallback_events = 0

    def d_hat(self, c):
        return float(self.d_true[c])

    def d_hat_all(self):
        return self.d_true.copy()

    def observe_period(self, c, Z, M):
        pass  # ground truth injected -- no need to actually learn


class _TrueRhoEst:
    def __init__(self, rho_true):
        self.rho_true = rho_true

    def rho_hat(self, counting="correct"):
        return self.rho_true

    def observe_slot(self, arrivals_by_c, new_episode_started):
        pass


class _TruePostSuccess:
    """Stands in for PostSuccessNHatEstimator: n_hat is ground truth from the
    start (not learned), so its `.observe` calls are no-ops."""

    def __init__(self, n_true):
        self.n_hat = n_true.copy()

    def observe(self, c, success):
        pass


@pytest.mark.parametrize("n_d_estimator", ["config_phase", "postsuccess"])
def test_learned_with_injected_oracle_values_reproduces_oracle_exactly(n_d_estimator):
    """With oracle parameters injected (n_hat=N_LINK, d_hat=D_TRUE, rho_hat=RHO,
    exploration off), the learned code path must reproduce the oracle policy's
    decisions exactly -- same code path, same rng calls in the same order --
    for every N_D_ESTIMATOR mode that plugs into the shared DHatEstimator
    machinery (config_phase, postsuccess)."""
    cfg = _small_cfg(EXPLORE="none", N_D_ESTIMATOR=n_d_estimator)
    world = make_world(cfg, np.random.default_rng(0))
    seed = 123

    oracle_result = run_simulation(cfg, world, ORACLE, seed=seed)

    from preface import engine as engine_mod

    originals = {
        "estimate_n_hat": engine_mod.estimate_n_hat,
        "DHatEstimator": engine_mod.DHatEstimator,
        "RhoHatEstimator": engine_mod.RhoHatEstimator,
        "PostSuccessNHatEstimator": engine_mod.PostSuccessNHatEstimator,
    }
    try:
        engine_mod.estimate_n_hat = lambda n_true, m, rng: (world.N_LINK.copy(), None)
        engine_mod.DHatEstimator = lambda n_producers, n_hat, q_hat_floor, prior: _TrueDHat(world.D_TRUE)
        engine_mod.RhoHatEstimator = lambda n_contents, window: _TrueRhoEst(world.RHO)
        engine_mod.PostSuccessNHatEstimator = lambda n_producers, prior: _TruePostSuccess(world.N_LINK)
        learned_result = run_simulation(cfg, world, LEARNED, seed=seed)
    finally:
        for name, orig in originals.items():
            setattr(engine_mod, name, orig)

    for key in ("SAT", "HR", "RToF", "mean_energy", "issued", "served", "hits",
                "energy_spent", "J", "episodes_started", "episodes_fetched",
                "episodes_expired", "episodes_gave_up"):
        assert oracle_result[key] == learned_result[key], f"[{n_d_estimator}] mismatch on {key}"
    assert np.array_equal(oracle_result["issued_by_c"], learned_result["issued_by_c"])
    assert np.array_equal(oracle_result["served_by_c"], learned_result["served_by_c"])


def test_determinism_same_seed_same_config():
    """A run must be reproducible from (config, seed) alone."""
    cfg = _small_cfg()
    world = make_world(cfg, np.random.default_rng(0))
    r1 = run_simulation(cfg, world, ORACLE, seed=42)
    r2 = run_simulation(cfg, world, ORACLE, seed=42)
    for key in ("SAT", "HR", "RToF", "mean_energy", "issued", "served", "energy_spent", "J"):
        assert r1[key] == r2[key]
    assert np.array_equal(r1["issued_by_c"], r2["issued_by_c"])

    r1_learned = run_simulation(cfg, world, LEARNED, seed=7)
    r2_learned = run_simulation(cfg, world, LEARNED, seed=7)
    for key in ("SAT", "HR", "RToF", "mean_energy", "fallback_events"):
        assert r1_learned[key] == r2_learned[key]
    assert np.array_equal(r1_learned["d_hat"], r2_learned["d_hat"])
    assert np.array_equal(r1_learned["rho_hat_correct"], r2_learned["rho_hat_correct"])


def test_determinism_independent_of_prior_calls():
    """No hidden module-level state: running something else first must not
    perturb a later (config, seed) run's outcome."""
    cfg = _small_cfg()
    world = make_world(cfg, np.random.default_rng(0))
    r_before = run_simulation(cfg, world, ORACLE, seed=99)

    _ = run_simulation(cfg, world, LEARNED, seed=1)
    _ = run_simulation(cfg, world, ORACLE, seed=2)

    r_after = run_simulation(cfg, world, ORACLE, seed=99)
    assert r_before["SAT"] == r_after["SAT"]
    assert r_before["energy_spent"] == r_after["energy_spent"]


def test_belief_monotone_nonincreasing_along_failure_run_in_engine():
    """Same invariant as tests/test_estimators.py, checked through the actual
    engine's belief dict rather than the standalone belief_update function.

    Scoped to the pre-confirmation (pure failure) phase of a period: under
    Change 1/Assumption 3, a SUCCESS jumps belief up to 1.0 (certainty the
    producer is awake for the rest of the period) -- correct, not a
    monotonicity violation, so a producer stops contributing once confirmed.
    Aggregated across many producers (rather than relying on one lucky/unlucky
    draw) so the test isn't sensitive to which specific producers happen to
    confirm quickly."""
    cfg = _small_cfg(N=30, C=5000, GAMMA=0.5, T_D=200, T_SLOTS=1,
                      D_LOW=0.9, D_HIGH=0.9, N_LINK_LOW=0.15, N_LINK_HIGH=0.15)
    world = make_world(cfg, np.random.default_rng(0))
    world.OFFSET[:] = 0  # keep every producer's period boundary well past t=60 (T_D=200) --
    # otherwise a random OFFSET can push a producer into a new period mid-test, legitimately
    # resetting its belief to the prior, which looks like (but isn't) a monotonicity violation.

    from preface.engine import SimState, forward_step_core

    state = SimState.new(cfg.N)
    for c in range(cfg.N):
        state.episode_start[c] = 0
        state.clock_start[c] = 0
        state.waiting[c] = 1

    rng_net = np.random.default_rng(0)
    d0_fn = lambda c: world.D_TRUE[c]  # noqa: E731

    beliefs = []
    prev_belief = dict.fromkeys(range(cfg.N))
    for t in range(60):
        pending_before = [c for c in range(cfg.N)
                           if c in state.episode_start and not state.period_confirmed.get(c, False)]
        if not pending_before:
            break
        for c in pending_before:
            prev_belief[c] = state.belief.get(c)
        forward_step_core(
            t, cfg, world, state,
            rho_arr=world.RHO, n_arr=world.N_LINK, d0_fn=d0_fn,
            use_rho_weight=True, explore="none", rng_net=rng_net,
        )
        for c in pending_before:
            if state.period_confirmed.get(c, False):
                continue  # this round confirmed -- belief jumped to 1.0 by design, not a violation
            cur = state.belief.get(c)
            if prev_belief[c] is not None and cur is not None:
                beliefs.append((prev_belief[c], cur))

    assert len(beliefs) >= 10, "test setup didn't produce enough pre-confirmation failure rounds to check"
    for prev, cur in beliefs:
        assert cur <= prev + 1e-12


# --------------------------------------------------------------------------- #
# Change 1 audit validation tests (written before the fix, per the task)
# --------------------------------------------------------------------------- #

def test_period_held_state_same_across_two_episodes_in_one_period():
    """Validation 1: two episodes for the same producer inside one T_D window
    must observe the same hidden_on -- the duty-cycle state is drawn once per
    *period* and held, not redrawn per episode (Assumption 2)."""
    from preface.engine import SimState, _ensure_period_state, forward_step_core

    cfg = _small_cfg(N=1, T_D=40, T_SLOTS=1)
    world = make_world(cfg, np.random.default_rng(0))
    world.OFFSET[:] = 0  # period boundaries at t=0, 40, 80, ... -- makes this test's timing exact

    state = SimState.new(cfg.N)
    d0_fn = lambda c: world.D_TRUE[c]  # noqa: E731

    # touch producer 0 at t=5 (episode 1, period 0) and again at t=25 (episode 2,
    # still period 0 since period=floor(t/40)) -- both must see the SAME period index
    k1 = _ensure_period_state(cfg, world, state, 0, t=5, d0_fn=d0_fn)
    k2 = _ensure_period_state(cfg, world, state, 0, t=25, d0_fn=d0_fn)
    assert k1 == k2 == 0

    # and the physical hidden state read directly from the world is identical
    # at both slots, by construction (it's a pure lookup, not a per-call draw)
    from preface.engine import period_index
    assert world.PERIOD_ON[0, period_index(world, 0, 5, cfg.T_D)] == world.PERIOD_ON[0, period_index(world, 0, 25, cfg.T_D)]

    # a touch at t=45 (period 1) must see a DIFFERENT period index
    k3 = _ensure_period_state(cfg, world, state, 0, t=45, d0_fn=d0_fn)
    assert k3 == 1
    assert k3 != k1


def test_belief_persists_across_episode_boundary_within_one_period():
    """A failure run that continues into a second episode within the same
    period must not have its belief reset to the prior -- only a period
    transition resets belief, not an episode boundary."""
    from preface.engine import SimState, _ensure_period_state

    cfg = _small_cfg(N=1, T_D=200, T_SLOTS=1)
    world = make_world(cfg, np.random.default_rng(0))
    world.OFFSET[:] = 0

    state = SimState.new(cfg.N)
    d0_fn = lambda c: world.D_TRUE[c]  # noqa: E731

    _ensure_period_state(cfg, world, state, 0, t=0, d0_fn=d0_fn)
    state.belief[0] = 0.1234  # simulate a belief that has decayed from several failed probes
    state.period_probes[0] = 3

    # a second "episode" touching producer 0 later in the SAME period must not
    # reset belief/period_probes -- _ensure_period_state is a no-op mid-period
    k = _ensure_period_state(cfg, world, state, 0, t=50, d0_fn=d0_fn)
    assert k == 0
    assert state.belief[0] == 0.1234
    assert state.period_probes[0] == 3

    # but a touch in the NEXT period must reset both
    _ensure_period_state(cfg, world, state, 0, t=250, d0_fn=d0_fn)
    assert state.belief[0] == world.D_TRUE[0]
    assert state.period_probes[0] == 0


def test_assumption_3_reacquisition_after_success_is_pure_channel_loss():
    """After a success at slot t, a re-acquisition at t' > t in the same
    period succeeds with probability n_i, not d_i * n_i -- Assumption 3.

    Driven through the real engine end to end: PostSuccessNHatEstimator's
    n_hat is, by construction, the empirical success rate of exactly these
    re-acquisition probes (Change 2C). D_LOW/D_HIGH are set deliberately low
    so d_i*n_i is far from n_i and the two are easy to tell apart; a small
    cache (C_H << N) forces frequent eviction-and-reacquisition so enough
    post-success samples accumulate within the horizon."""
    cfg = forwarding_suite(
        N=20, T_SLOTS=40_000, D_LOW=0.15, D_HIGH=0.35,
        N_LINK_LOW=0.5, N_LINK_HIGH=0.9, C_H=2, T_D=30,
        N_D_ESTIMATOR="postsuccess", EXPLORE="epsilon",
    )
    world = make_world(cfg, np.random.default_rng(0))

    from preface.engine import calibrate_lambda
    lam = calibrate_lambda(cfg, world, LEARNED, target_energy=2.0, seed=0)
    result = run_simulation(cfg.with_(LAM=lam), world, LEARNED, seed=0)

    n_hat = result["n_hat"]
    d_true, n_true = world.D_TRUE, world.N_LINK

    # only trust producers with enough post-success samples for a tight SE;
    # low-popularity producers may simply never reach re-acquisition within
    # this horizon, which is fine -- the test only needs *some* to converge
    from preface.engine import _summarize  # noqa: F401  (sanity import, unused directly)
    well_sampled = n_hat != 0.5  # 0.5 is the untouched prior -- exclude producers with zero samples
    assert well_sampled.sum() >= 5, "too few producers reached re-acquisition to test Assumption 3 meaningfully"

    err_to_n = np.abs(n_hat[well_sampled] - n_true[well_sampled])
    err_to_dn = np.abs(n_hat[well_sampled] - d_true[well_sampled] * n_true[well_sampled])
    assert np.median(err_to_n) < 0.1, f"post-success n_hat not converging to n_i (median err {np.median(err_to_n):.3f})"
    assert np.median(err_to_n) < np.median(err_to_dn), "post-success n_hat is closer to d_i*n_i than to n_i -- Assumption 3 violated"
