"""Core per-slot simulation engine: forwarding policies (oracle / FRESH / vanilla
/ LA / learned) sharing one threshold/ranking core, parameterized by *where the
decision parameters come from* rather than hardcoded globals -- this is what
lets the oracle-equivalence unit test (tests/test_engine.py) hold exactly.

Faithful port of PreFACE_forwarding.ipynb's forward_step / forward_step_fresh /
forward_step_vanilla / forward_step_la (cells 11, 17, 25, 36), restructured
around explicit SimConfig/World/SimState instead of module globals.

ROOT-DEFECT FIX (audit finding, "Change 1"): the router's belief about a
producer's duty-cycle state -- and the physical hidden state itself -- is now
held per *real* T_D-aligned calendar period (world.PERIOD_ON, world.OFFSET),
not redrawn per episode. Assumption 2 states the state is drawn once per
period and held for the whole of it; the previous version redrew it per
episode, so two episodes for the same producer inside one T_D window got
independent draws, and forward_step_la (which already used the real calendar)
was running against different physics than forward_step_core. Fixed by:

  - looking up world.PERIOD_ON[c, period_index(c, t)] directly at probe time
    (no per-state caching of the hidden draw at all -- it's a pure function
    of the world and the current slot, so there's nothing to invalidate);
  - making state.belief[c] and the per-period probe count/confirmation status
    persist across episode boundaries within one period (reset only at a
    *period* transition, detected in _ensure_period_state, which also
    finalizes the previous period's (Z, M) observation for whichever d/n
    estimator is active -- a failure run that continues into a second
    episode within the same period is still evidence about the same hidden
    state, so it must not be discarded when the first episode closes);
  - once a period's first success occurs (Assumption 3: the producer is now
    provably awake for the rest of the period), belief[c] is set to 1.0 and
    every further probe that period is routed as a clean Bernoulli(n_i)
    trial rather than re-entering the d/n identification bookkeeping -- this
    is also the "free configuration phase" Change 2's postsuccess n_hat
    estimator consumes (see estimators.PostSuccessNHatEstimator).

This is a physics change: it moves SAT/HR/RToF numbers, most visibly for
FRESH (whose stopping rule now actually benefits from within-period
persistence the way the paper's Assumption 3 promises) and for the learned
policy at high LAM (fewer wasted "it just happened to work this time"
non-events). See FINDINGS.md for the before/after diff.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .config import SimConfig
from .estimators import (
    DHatEstimator,
    JointMLEEstimator,
    JointMomentsEstimator,
    PostSuccessNHatEstimator,
    RhoHatEstimator,
    belief_update,
    estimate_n_hat,
)
from .world import World


@dataclass
class PolicySpec:
    name: str
    kind: str                    # "threshold" | "vanilla" | "la"
    use_rho_weight: bool = True  # threshold kind only: drop rho_c from the gain (FRESH)
    info: str = "oracle"         # threshold kind only: "oracle" | "learned"
    budgeted: bool = False       # la kind only: obey PROBE_BUDGET (see LA_BUDGET)


ORACLE = PolicySpec("oracle", "threshold", use_rho_weight=True, info="oracle")
FRESH = PolicySpec("fresh", "threshold", use_rho_weight=False, info="oracle")
VANILLA = PolicySpec("vanilla", "vanilla")
LA = PolicySpec("la", "la")
# LA as published has no representation of an energy budget at all, so its
# curve along the B axis is flat by construction and the comparison there is
# not a comparison. LA_BUDGET is the same rule -- one attempt per producer per
# duty-cycle period, no belief, no demand weight -- throttled to the same
# per-slot radio budget every other policy obeys, so the B axis measures the
# rule rather than the omission. Ordering is oldest-episode-first, as in the
# NFD baseline, since LA has no ranking of its own to express.
LA_BUDGET = PolicySpec("la_budget", "la", budgeted=True)
# NFD BestRoute/ASF. Assumption 2 gives one next hop per name, so interface
# ranking -- the whole of what separates BestRoute from ASF -- is degenerate
# here and the two coincide. What survives is their retransmission behaviour:
# re-express the Interest until its lifetime expires, suppressed to at most one
# retransmission per RETX_INTERVAL slots, with no energy price anywhere in the
# decision. The suppression interval is the knob that makes the strategy
# energy-matchable; NFD's own default is an exponential backoff over a fixed
# range, which is one setting of it.
NFD = PolicySpec("nfd", "nfd")
LEARNED = PolicySpec("learned", "threshold", use_rho_weight=True, info="learned")
LEARNED_FRESH_WEIGHTING = PolicySpec("learned_fresh", "threshold", use_rho_weight=False, info="learned")

LA_MAX_ATTEMPTS = 1


def residual(born: int, now: int, cfg: SimConfig) -> int:
    return cfg.residual_cap - (now - born)


def period_index(world: World, c: int, t: int, T_D: int) -> int:
    return (t + world.OFFSET[c]) // T_D


def clock_origin(cfg: SimConfig, world: World, c: int, t: int) -> int:
    """Slot from which an episode opened at t counts its freshness: the producer's publication
    at the start of its current period (Eq. rtof), or the opening slot itself under the
    legacy cfg.FRESHNESS_CLOCK="episode"."""
    if cfg.FRESHNESS_CLOCK == "episode":
        return t
    if cfg.FRESHNESS_CLOCK != "publication":
        raise ValueError(f"unknown FRESHNESS_CLOCK {cfg.FRESHNESS_CLOCK!r}")
    return t - (t + int(world.OFFSET[c])) % cfg.T_D


# kept as an alias: pre-Change-1 code (and the paper's own LA baseline) calls
# this "_period_index"; several call sites/tests still use that name.
_period_index = period_index


@dataclass
class SimState:
    N: int
    cache_born: dict = field(default_factory=dict)
    episode_start: dict = field(default_factory=dict)   # episode-scoped: consumer aggregation window
    clock_start: dict = field(default_factory=dict)     # episode-scoped: where its freshness clock starts (cfg.FRESHNESS_CLOCK)
    waiting: dict = field(default_factory=dict)          # episode-scoped
    last_used: dict = field(default_factory=dict)
    hit_count: dict = field(default_factory=dict)   # LFU: hits since admission

    # period-scoped (persist across episode boundaries within one T_D-aligned
    # period; reset only at a period transition -- see _ensure_period_state):
    belief: dict = field(default_factory=dict)
    belief_period: dict = field(default_factory=dict)   # c -> period index `belief[c]` pertains to
    period_probes: dict = field(default_factory=dict)   # c -> pre-confirmation probes spent this period
    period_confirmed: dict = field(default_factory=dict)  # c -> True once a success has occurred this period

    cfpc_I: dict = field(default_factory=dict)       # CFPC: requests per content this interval
    cfpc_P: dict = field(default_factory=dict)       # CFPC: EWMA request count per content
    cfpc_Itot: int = 0                               # CFPC: total requests this interval
    cfpc_ThP: float = 0.0                            # CFPC: EWMA of the mean request count
    cfpc_ThF: float = 0.0                            # CFPC: EWMA of the mean FreshnessPeriod
    last_probe: dict = field(default_factory=dict)   # NFD BestRoute: slot of c's last retransmission
    retx_gap: dict = field(default_factory=dict)     # NFD BestRoute: c's current suppression interval
    la_strikes: dict = field(default_factory=dict)
    la_strikes_period: dict = field(default_factory=dict)

    # The live price. Set to cfg.LAM at construction and left alone unless
    # cfg.DUAL_ONLINE, in which case the per-slot dual update drives it. Every
    # decision rule reads state.lam, never cfg.LAM, so the two paths differ
    # only in whether anything writes to it.
    lam: float = 0.0
    dual_trace: list = field(default_factory=list)
    m_c: np.ndarray = None              # analytic mean PIT batch size per content (INDEX="batch")
    # time-to-service, accumulated purely for reporting: slots from the
    # episode opening (first unserved request for c) to the slot its fetch
    # completes, weighted by the requests that fetch serves. Writes nothing
    # any decision reads, so it cannot perturb a trajectory.
    delay_weighted: float = 0.0
    cont_c: np.ndarray = None           # cache continuation multiplier (INDEX="batch_cont")

    issued: int = 0
    served: int = 0
    hits: int = 0
    energy_spent: float = 0.0
    J: float = 0.0
    episodes_started: int = 0
    episodes_fetched: int = 0
    episodes_expired: int = 0
    episodes_gave_up: int = 0

    issued_by_c: np.ndarray = None
    served_by_c: np.ndarray = None

    # learned-policy only
    is_learned: bool = False
    n_hat: np.ndarray = None            # config_phase mode: static array; postsuccess: live-updated alias
    d_est: DHatEstimator = None         # config_phase / postsuccess modes
    joint_est: object = None            # mle / moments modes (JointMLEEstimator | JointMomentsEstimator)
    n_hat_source: PostSuccessNHatEstimator = None  # postsuccess mode only
    rho_est: RhoHatEstimator = None
    config_phase_probes: int = 0
    exploration_probes: int = 0         # probes forced by --explore epsilon/identify, bypassing the gain threshold
    M_ge_2_achieved: np.ndarray = None  # per-producer: has any period ever reached M>=2 (identifiability, Change 3)

    @classmethod
    def new(cls, N: int) -> "SimState":
        return cls(N=N, issued_by_c=np.zeros(N), served_by_c=np.zeros(N),
                    M_ge_2_achieved=np.zeros(N, dtype=bool))

    def _delete_episode(self, c) -> None:
        """Episode-scoped cleanup only. Deliberately does NOT touch belief,
        belief_period, period_probes, or period_confirmed -- those persist
        until a period transition (Change 1)."""
        self.episode_start.pop(c, None)
        self.clock_start.pop(c, None)
        self.waiting.pop(c, None)


def _retention_utility(cfg: SimConfig, world: World, state: SimState, c: int, born: int, t: int,
                       alpha: float, measured: bool = False) -> float:
    """Eq. lu's retention utility U_c(t) = rho_c * R_c / (p^_i n_{i(c)})^alpha, with
    R_c the copy's residual freshness and p^_i in {1, d_i} (current period or older).
    alpha=0 -> LU, alpha=1 -> CALU.

    measured=True ("luf") substitutes the router's own observed request count
    for the oracle rho_c. That is the distinguishing feature of the
    popularity-aware retention schemes this work is compared against, which
    estimate popularity from traffic rather than being given it; it is written
    from their published description and is not a port of any one of them."""
    R_c = max(0, residual(born, t, cfg))
    rho = float(state.issued_by_c[c]) if measured else float(world.RHO[c])
    # CALU's duty-cycle term: p^_i = 1 while the copy is of its producer's current period
    # (the producer answered it), d_i once the copy has outlived that period.
    p_hat = float(world.D_TRUE[c]) if t - born >= cfg.T_D else 1.0
    return rho * R_c / ((p_hat * float(world.N_LINK[c])) ** alpha)


def _admit_to_cache(cfg: SimConfig, world: World, state: SimState, c: int, t: int,
                    rng_admit: np.random.Generator | None = None) -> None:
    """Retention step. cfg.RETENTION="lru" is the historical behaviour (evict
    least-recently-used, admit unconditionally) and is preserved bit-for-bit;
    "lu"/"calu" implement Eq. 11 with conditional admission, "lfu" the
    frequency baseline."""
    if cfg.C_H <= 0:
        return  # forwarding-only configuration (Remark 2's K=0 reduction)
    born_new = state.clock_start[c]
    mode = cfg.RETENTION

    if len(state.cache_born) >= cfg.C_H and c not in state.cache_born:
        if mode == "lru":
            worst_c = min(state.cache_born, key=lambda k: state.last_used.get(k, state.cache_born[k]))
        elif mode in ("lu", "calu", "luf"):
            alpha = 1.0 if mode == "calu" else 0.0
            meas = (mode == "luf")
            key = lambda k: _retention_utility(cfg, world, state, k, state.cache_born[k], t, alpha, meas)
            worst_c = min(state.cache_born, key=key)
            u_worst = key(worst_c)
            if _retention_utility(cfg, world, state, c, born_new, t, alpha, meas) <= u_worst:
                return  # not worth a slot: admission is conditional under Eq. 11
        elif mode == "cfpc":
            # Amadeo et al., Sec. III-C. Popular long-lived packets are always
            # cached; popular short-lived ones with probability FP/Theta_F;
            # unpopular ones never, once the store is saturated. Replacement is
            # LRU, as in that paper's evaluation.
            if state.cfpc_P.get(c, 0.0) < state.cfpc_ThP:
                return                                  # not popular: not cached
            fp = float(cfg.residual_cap)
            if state.cfpc_ThF > 0 and fp < state.cfpc_ThF:
                if rng_admit is None or rng_admit.random() > fp / state.cfpc_ThF:
                    return                              # short-lived: probabilistic
            worst_c = min(state.cache_born,
                          key=lambda k: state.last_used.get(k, state.cache_born[k]))
        elif mode == "lfu":
            # Textbook LFU: rank residents by hits accrued *since admission*,
            # and admit unconditionally as LRU does. Counting every issued
            # request instead (including those arriving while the item was not
            # resident) would hand the baseline a global popularity oracle and
            # make it a different, much stronger rule -- it ties CALU when so
            # implemented, which is a property of the instrumentation and not
            # of the policy.
            worst_c = min(state.cache_born, key=lambda k: state.hit_count.get(k, 0))
        else:
            raise ValueError(f"unknown RETENTION {cfg.RETENTION!r}")
        del state.cache_born[worst_c]
        state.last_used.pop(worst_c, None)
        state.hit_count.pop(worst_c, None)

    if c not in state.cache_born:
        state.hit_count[c] = 0
    state.cache_born[c] = born_new
    state.last_used[c] = born_new


def expire_cache(t: int, cfg: SimConfig, state: SimState) -> None:
    for c in [c for c, born in state.cache_born.items() if residual(born, t, cfg) <= 0]:
        del state.cache_born[c]
        state.last_used.pop(c, None)
        state.hit_count.pop(c, None)


CFPC_ALPHA = 0.125   # Amadeo et al. fix the EWMA weight at 0.125


def cfpc_tick(t: int, cfg: SimConfig, state: SimState) -> None:
    """CFPC's periodic parameter update, eqs (1)-(5).

    The interval is T = min_c FP(c), the shortest freshness period in the
    catalogue; contents here are homogeneous in lifetime, so T = residual_cap.
    At each boundary the per-content request counts become an EWMA P_c, the
    popularity threshold becomes the EWMA of the *mean* count I_tot/M, and the
    freshness threshold the EWMA of the mean FreshnessPeriod.

    Note on (1)-(4): the paper samples popularity as the share I_c/I_tot but
    thresholds it against the mean count I_tot/M, which are not commensurable.
    We use the dimensionally consistent reading -- count against mean count,
    equivalently share against 1/M -- which is the comparison (3)-(4) describe
    and which preserves the intended test, "requested more than the average
    content".
    """
    T = cfg.residual_cap
    if t == 0 or t % T:
        return
    a = CFPC_ALPHA
    M = len(state.cfpc_I)
    for c, n in state.cfpc_I.items():
        state.cfpc_P[c] = (1 - a) * state.cfpc_P.get(c, 0.0) + a * n
    for c in [c for c, v in state.cfpc_P.items() if v <= 0.0]:
        del state.cfpc_P[c]                       # CT eviction when P reaches 0
    mean_count = state.cfpc_Itot / M if M else 0.0
    state.cfpc_ThP = (1 - a) * state.cfpc_ThP + a * mean_count
    # every content carries the same FreshnessPeriod here, so the mean is it
    state.cfpc_ThF = (1 - a) * state.cfpc_ThF + a * float(cfg.residual_cap)
    state.cfpc_I.clear()
    state.cfpc_Itot = 0


def route_arrivals(t: int, cfg: SimConfig, world: World, state: SimState, rng_arrivals: np.random.Generator):
    """Cache hit / PIT aggregation / new-episode routing (Section 1.4 i-iii).
    Returns (arrivals_by_c, new_episode_started) for the rho_hat estimator."""
    if cfg.RETENTION == "cfpc":
        cfpc_tick(t, cfg, state)
    arrivals = rng_arrivals.binomial(cfg.C, cfg.GAMMA * world.p_pop)
    arrivals_by_c: dict[int, int] = {}
    new_episode_started: set[int] = set()

    for c in np.flatnonzero(arrivals):
        c = int(c)
        n_arr = int(arrivals[c])
        arrivals_by_c[c] = n_arr
        state.issued += n_arr
        state.issued_by_c[c] += n_arr
        state.cfpc_I[c] = state.cfpc_I.get(c, 0) + n_arr
        state.cfpc_Itot += n_arr

        if c in state.cache_born:
            state.hits += n_arr
            state.served += n_arr
            state.served_by_c[c] += n_arr
            state.J += n_arr * residual(state.cache_born[c], t, cfg)
            state.last_used[c] = t
            state.hit_count[c] = state.hit_count.get(c, 0) + n_arr
        elif c in state.episode_start:
            state.waiting[c] = state.waiting.get(c, 0) + n_arr
        else:
            state.episode_start[c] = t
            state.clock_start[c] = clock_origin(cfg, world, c, t)
            state.waiting[c] = n_arr
            state.episodes_started += 1
            new_episode_started.add(c)

    return arrivals_by_c, new_episode_started


def _record_period_learned(cfg: SimConfig, state: SimState, c: int, M: int, k: int | None) -> None:
    """Dispatch a resolved period's (M, k) record -- k = 1-indexed position of
    the first success, or None if the period ended (transition or episode
    give-up/expiry) without one -- to whichever d/n estimator is active. A
    no-op for oracle/FRESH (state.is_learned is False) and for M<=0 (a period
    nobody ever probed carries no information)."""
    if not state.is_learned or M <= 0:
        return
    if cfg.N_D_ESTIMATOR in ("config_phase", "postsuccess"):
        state.d_est.observe_period(c, Z=1 if k is not None else 0, M=M)
    elif cfg.N_D_ESTIMATOR in ("mle", "moments"):
        state.joint_est.observe_period(c, M=M, k=k)
    if M >= 2:
        state.M_ge_2_achieved[c] = True


def _ensure_period_state(cfg: SimConfig, world: World, state: SimState, c: int, t: int, d0_fn) -> int:
    """Look up (and if needed, roll over) producer c's current T_D-aligned
    period. On a transition, finalizes the *previous* period's (M, k=None)
    observation if it was never confirmed (a confirmed period's Z=1
    observation was already recorded at the moment of first success, in the
    probing loop -- not here, to avoid double-counting), then resets
    belief/period_probes/period_confirmed for the new period. Called every
    slot for every producer with a pending episode, since an episode (up to
    T_D slots) can straddle a period boundary depending on world.OFFSET."""
    k = period_index(world, c, t, cfg.T_D)
    if state.belief_period.get(c) != k:
        if c in state.belief_period:  # not the producer's very first-ever touch
            prev_M = state.period_probes.get(c, 0)
            prev_confirmed = state.period_confirmed.get(c, False)
            if prev_M > 0 and not prev_confirmed:
                _record_period_learned(cfg, state, c, M=prev_M, k=None)
        state.belief_period[c] = k
        state.belief[c] = d0_fn(c)
        state.period_probes[c] = 0
        state.period_confirmed[c] = False
    return k


def forward_step_core(
    t: int,
    cfg: SimConfig,
    world: World,
    state: SimState,
    *,
    rho_arr: np.ndarray,
    n_arr: np.ndarray,
    d0_fn,
    use_rho_weight: bool,
    explore: str,
    rng_net: np.random.Generator,
    rng_explore: np.random.Generator | None = None,
) -> None:
    """One slot of the demand-weighted (or FRESH, if use_rho_weight=False) threshold
    probing rule (Eqs. 2, 7-8), parameterized by rho_arr/n_arr/d0_fn so the same
    code path serves oracle, FRESH, and learned info sources."""
    for c in state.episode_start:
        _ensure_period_state(cfg, world, state, c, t, d0_fn)

    ranked = []
    for c in state.episode_start:
        remaining = cfg.T_D - (t - state.clock_start[c])
        # value of a success: the deadline is T_D (the belief resets when the
        # producer redraws), but what the fetched copy is *worth* runs to
        # residual_cap. The two coincide unless R_D is set.
        # Assumption 6: a delivered copy is servable for residual_cap (the Data
        # packet's freshness period R_D >= T_D), so that -- not the refresh
        # interval -- is what a success is worth. `remaining` stays T_D-based
        # just below, where it bounds the episode: the belief is only valid
        # within one duty-cycle period. R_D = T_D collapses the two.
        value = residual(state.clock_start[c], t, cfg)
        if remaining <= 0:
            ranked.append((-np.inf, c, remaining))
            continue
        belief_for_gain = state.belief[c]
        if explore == "floor":
            belief_for_gain = max(belief_for_gain, cfg.D_MIN)
        if not use_rho_weight:
            rho_c = 1.0
        elif cfg.INDEX == "batch":
            # Section IV-B's first factor: (10) credits a probe with rho_c, one
            # slot's arrival *rate*, but a success serves the whole batch that
            # PIT-aggregated behind c. m_c is the analytic mean batch size, so
            # rho_c * m_c is what the probe actually earns. Correcting this
            # term alone is the experiment Remark 3 leaves undone.
            rho_c = rho_arr[c] * state.m_c[c]
        elif cfg.INDEX == "batch_cont":
            # Both factors of Section IV-B's decomposition at once: the batch
            # weight above, times the continuation value of the cache entry a
            # success creates. A fetched copy that is retained serves the rest
            # of the period's arrival groups as hits, so a hot item earns
            # batches_c fetches' worth of service from one probe. Cold items
            # get no continuation because they are evicted before reuse.
            # First-order by construction -- it assumes retention for the whole
            # residual window -- but it is the term (10) omits entirely.
            rho_c = rho_arr[c] * state.m_c[c] * state.cont_c[c]
        elif cfg.INDEX == "pending":
            # credit the probe with the requests actually waiting behind c, not
            # with one slot's arrival rate (review item 14)
            rho_c = float(state.waiting.get(c, 0))
        else:
            rho_c = rho_arr[c]
        # Remark 2 promoted into the rule. A probe's expected energy is
        # e_bar_i = d_i n_i e^R + (1 - d_i n_i) e^N, so what a probe must earn
        # to be worth issuing depends on how likely it is to be answered: a
        # long-shot probe is priced at nearly the full failure cost. Written
        # as e^N + p(e^R - e^N) so that E_FAIL_RATIO=1 collapses to the
        # outcome-independent (6) bit-for-bit, with no rounding drift.
        p_succ = belief_for_gain * n_arr[c]
        e_bar = (cfg.C_ENERGY * (cfg.E_FAIL_RATIO + p_succ * (1.0 - cfg.E_FAIL_RATIO))
                 if cfg.PRICE_PREMIUM else cfg.C_ENERGY)
        gain = rho_c * belief_for_gain * n_arr[c] * value - state.lam * e_bar
        ranked.append((gain, c, remaining))
    ranked.sort(key=lambda x: x[0], reverse=True)

    # expire anyone whose freshness ran out, regardless of exploration
    still_pending = []
    for gain, c, remaining in ranked:
        if remaining <= 0:
            state.episodes_expired += 1
            state._delete_episode(c)
        else:
            still_pending.append((gain, c, remaining))

    forced_cs: set = set()
    if explore == "epsilon" and still_pending and rng_explore is not None:
        # each of the PROBE_BUDGET probe *slots* this round independently ignores
        # the threshold w.p. eps_t and is spent on a uniformly chosen still-pending item
        eps_t = min(1.0, cfg.EPS_A / (cfg.EPS_B + t))
        available = [c for _, c, _ in still_pending]
        for _ in range(min(cfg.PROBE_BUDGET, len(available))):
            if rng_explore.random() < eps_t:
                idx = int(rng_explore.integers(0, len(available)))
                forced_cs.add(available.pop(idx))
            if not available:
                break
    elif explore == "cover" and still_pending:
        # Coverage floor: every pending producer with no probe yet this
        # period is forced once, which is exactly the sampling discipline LA
        # gets for free from its one-attempt-per-period rule. Tests whether
        # LA's advantage under estimated parameters is the coverage its rule
        # implies rather than anything about the rule itself
        # (Remark on learning feedback).
        for _, c, _ in still_pending:
            if state.period_probes.get(c, 0) == 0 and not state.period_confirmed.get(c, False):
                forced_cs.add(c)
            if len(forced_cs) >= cfg.PROBE_BUDGET:
                break
    elif explore == "identify" and still_pending and state.is_learned:
        # Change 3: targeted remedy for identifiability (not just convergence) --
        # force a second probe on any pending producer stuck at exactly one
        # pre-confirmation probe this period with no success yet, until it
        # reaches M>=2 at least once. Deterministic selection, not random.
        for _, c, _ in still_pending:
            if state.period_probes.get(c, 0) == 1 and not state.period_confirmed.get(c, False) \
                    and not state.M_ge_2_achieved[c]:
                forced_cs.add(c)
            if len(forced_cs) >= cfg.PROBE_BUDGET:
                break

    forced_items = [(gain, c, remaining) for gain, c, remaining in still_pending if c in forced_cs]
    exploit_items = [(gain, c, remaining) for gain, c, remaining in still_pending if c not in forced_cs]
    order = forced_items + exploit_items  # forced items probed first, bypassing the gain check

    probed = 0
    for gain, c, remaining in order:
        is_forced = c in forced_cs
        if not is_forced and gain < 0:
            state.episodes_gave_up += 1
            state._delete_episode(c)
            continue
        if probed >= cfg.PROBE_BUDGET:
            continue
        probed += 1
        if is_forced:
            state.exploration_probes += 1

        was_confirmed = state.period_confirmed.get(c, False)
        if not was_confirmed:
            state.period_probes[c] = state.period_probes.get(c, 0) + 1

        k_period = state.belief_period[c]
        producer_on = bool(world.PERIOD_ON[c, k_period])   # Change 1: real per-period hidden state, not a per-episode draw
        success = producer_on and (rng_net.random() < world.N_LINK[c])
        # charged after the outcome so a failure can cost more than a success
        # (cfg.E_FAIL_RATIO=1.0 reproduces the outcome-independent model exactly)
        state.energy_spent += cfg.C_ENERGY * (1.0 if success else cfg.E_FAIL_RATIO)

        if was_confirmed and state.is_learned and state.n_hat_source is not None:
            # Assumption 3 / Change 2C: producer proven awake this period already --
            # every further probe is a clean Bernoulli(n_i) trial, a free config phase.
            state.n_hat_source.observe(c, success)

        if success:
            waiting_c = state.waiting[c]
            state.served += waiting_c
            state.delay_weighted += waiting_c * (t - state.episode_start[c])
            state.served_by_c[c] += waiting_c
            # Delivered freshness is credited on the residual-copy scale
            # (R_D), the same one a cache hit uses and the same one
            # expire_cache enforces, so an item is worth the same whether it
            # arrived fresh or from the store. `remaining` stays T_D-based
            # where it belongs -- the forwarding decision, since probing past
            # the content lifetime is pointless. In every suite with
            # R_D is None the two coincide, so only the caching suite moves.
            state.J += waiting_c * residual(state.clock_start[c], t, cfg)
            state.episodes_fetched += 1
            _admit_to_cache(cfg, world, state, c, t, rng_net)
            if not was_confirmed:
                _record_period_learned(cfg, state, c, M=state.period_probes[c], k=state.period_probes[c])
                state.period_confirmed[c] = True
            state.belief[c] = 1.0  # Assumption 3: certain the producer is on for the rest of this period
            state._delete_episode(c)
        else:
            if not was_confirmed:
                d, ni = state.belief[c], n_arr[c]
                state.belief[c] = belief_update(d, ni)
            # else: confirmed and failed this probe -- pure channel loss; belief
            # stays 1.0 (d-certainty is unaffected), already handled above


def forward_step_vanilla(t: int, cfg: SimConfig, world: World, state: SimState, rng_net: np.random.Generator) -> None:
    """Single attempt, no retry, no belief/threshold (cell 25). Reads the real
    per-period hidden state (Change 1) rather than drawing a fresh one per
    attempt, for consistency with forward_step_core/forward_step_la -- not
    otherwise exercised by any experiment in this deliverable."""
    pending = sorted(state.episode_start, key=lambda c: state.episode_start[c])
    probed = 0
    for c in pending:
        remaining = cfg.T_D - (t - state.clock_start[c])
        if remaining <= 0:
            state.episodes_expired += 1
            state._delete_episode(c)
            continue
        if probed >= cfg.PROBE_BUDGET:
            continue
        probed += 1

        k = period_index(world, c, t, cfg.T_D)
        producer_on = bool(world.PERIOD_ON[c, k])
        success = producer_on and (rng_net.random() < world.N_LINK[c])
        # charged after the outcome, as in forward_step_core: every strategy
        # pays the same failure premium, or the matched-energy comparison is
        # rigged in favour of whichever one wastes more probes.
        state.energy_spent += cfg.C_ENERGY * (1.0 if success else cfg.E_FAIL_RATIO)
        if success:
            waiting_c = state.waiting[c]
            state.served += waiting_c
            state.delay_weighted += waiting_c * (t - state.episode_start[c])
            state.served_by_c[c] += waiting_c
            # Delivered freshness is credited on the residual-copy scale
            # (R_D), the same one a cache hit uses and the same one
            # expire_cache enforces, so an item is worth the same whether it
            # arrived fresh or from the store. `remaining` stays T_D-based
            # where it belongs -- the forwarding decision, since probing past
            # the content lifetime is pointless. In every suite with
            # R_D is None the two coincide, so only the caching suite moves.
            state.J += waiting_c * residual(state.clock_start[c], t, cfg)
            state.episodes_fetched += 1
            _admit_to_cache(cfg, world, state, c, t, rng_net)
        else:
            state.episodes_gave_up += 1
        state._delete_episode(c)


def forward_step_nfd(t: int, cfg: SimConfig, world: World, state: SimState,
                     rng_net: np.random.Generator) -> None:
    """NFD BestRoute/ASF: persist until the Interest lifetime expires, one
    transmission per suppression interval, no budget and no demand weight.

    Items are served oldest-episode-first when the per-slot radio budget binds,
    which is the arrival order NFD's PIT would present; there is no ranking to
    apply, since Assumption 2 leaves one next hop per name.
    """
    probed = 0
    for c in sorted(state.episode_start, key=lambda k: state.episode_start[k]):
        remaining = cfg.T_D - (t - state.clock_start[c])
        if remaining <= 0:
            state.episodes_expired += 1
            state.last_probe.pop(c, None)
            state.retx_gap.pop(c, None)
            state._delete_episode(c)
            continue
        gap = state.retx_gap.get(c, cfg.RETX_INTERVAL)
        if t - state.last_probe.get(c, -10**9) < gap:
            continue
        if probed >= cfg.PROBE_BUDGET:
            continue
        probed += 1
        state.last_probe[c] = t
        if cfg.RETX_BACKOFF:
            state.retx_gap[c] = min(cfg.RETX_MAX, max(1, int(round(gap * cfg.RETX_MULT))))

        k = period_index(world, c, t, cfg.T_D)
        producer_on = bool(world.PERIOD_ON[c, k])
        success = producer_on and (rng_net.random() < world.N_LINK[c])
        # see forward_step_vanilla: the premium applies to every strategy
        state.energy_spent += cfg.C_ENERGY * (1.0 if success else cfg.E_FAIL_RATIO)
        if success:
            waiting_c = state.waiting[c]
            state.served += waiting_c
            state.delay_weighted += waiting_c * (t - state.episode_start[c])
            state.served_by_c[c] += waiting_c
            state.J += waiting_c * residual(state.clock_start[c], t, cfg)
            state.episodes_fetched += 1
            _admit_to_cache(cfg, world, state, c, t, rng_net)
            state.last_probe.pop(c, None)
            state.retx_gap.pop(c, None)
            state._delete_episode(c)


def forward_step_la(t: int, cfg: SimConfig, world: World, state: SimState,
                    rng_net: np.random.Generator, budgeted: bool = False) -> None:
    """Naive (LA): one attempt per real duty-cycle period, using the actual
    periodic background (cell 36) -- unchanged by Change 1, since this baseline
    already read the real calendar.

    budgeted=False is LA as published: no energy budget, so every pending item
    is attempted every period however many that is. budgeted=True (LA_BUDGET)
    caps the attempts at PROBE_BUDGET per slot, oldest episode first, which is
    the only change needed to make the B axis meaningful for this baseline."""
    order = (sorted(state.episode_start, key=lambda k: state.episode_start[k])
             if budgeted else list(state.episode_start))
    probed = 0
    for c in order:
        if budgeted and probed >= cfg.PROBE_BUDGET:
            break
        remaining = cfg.T_D - (t - state.clock_start[c])
        if remaining <= 0:
            state.episodes_expired += 1
            state._delete_episode(c)
            continue

        k = period_index(world, c, t, cfg.T_D)
        if state.la_strikes_period.get(c) != k:
            state.la_strikes[c] = 0
            state.la_strikes_period[c] = k
        if state.la_strikes[c] >= LA_MAX_ATTEMPTS:
            state.episodes_gave_up += 1
            state._delete_episode(c)
            continue

        probed += 1
        producer_on = bool(world.PERIOD_ON[c, k])
        success = producer_on and (rng_net.random() < world.N_LINK[c])
        # see forward_step_vanilla: the premium applies to every strategy
        state.energy_spent += cfg.C_ENERGY * (1.0 if success else cfg.E_FAIL_RATIO)
        if success:
            waiting_c = state.waiting[c]
            state.served += waiting_c
            state.delay_weighted += waiting_c * (t - state.episode_start[c])
            state.served_by_c[c] += waiting_c
            # Delivered freshness is credited on the residual-copy scale
            # (R_D), the same one a cache hit uses and the same one
            # expire_cache enforces, so an item is worth the same whether it
            # arrived fresh or from the store. `remaining` stays T_D-based
            # where it belongs -- the forwarding decision, since probing past
            # the content lifetime is pointless. In every suite with
            # R_D is None the two coincide, so only the caching suite moves.
            state.J += waiting_c * residual(state.clock_start[c], t, cfg)
            state.episodes_fetched += 1
            _admit_to_cache(cfg, world, state, c, t, rng_net)
            state._delete_episode(c)
        else:
            state.la_strikes[c] += 1
            if state.la_strikes[c] >= LA_MAX_ATTEMPTS:
                state.episodes_gave_up += 1
                state._delete_episode(c)


def _setup_learned_estimators(cfg: SimConfig, world: World, state: SimState, rng_config: np.random.Generator) -> None:
    state.is_learned = True
    state.rho_est = RhoHatEstimator(cfg.N, cfg.RHO_WINDOW)

    if cfg.N_D_ESTIMATOR == "config_phase":
        n_hat, _ = estimate_n_hat(world.N_LINK, cfg.CONFIG_PROBES, rng_config)
        state.n_hat = n_hat
        state.config_phase_probes = cfg.CONFIG_PROBES * cfg.N
        # Change 2: the config phase is a real energy cost -- charge it, don't subsidize it.
        state.energy_spent += cfg.CONFIG_PROBES * cfg.N * cfg.C_ENERGY
        state.d_est = DHatEstimator(cfg.N, n_hat, cfg.Q_HAT_FLOOR, cfg.D_HAT_PRIOR)
    elif cfg.N_D_ESTIMATOR == "postsuccess":
        state.n_hat_source = PostSuccessNHatEstimator(cfg.N, prior=cfg.D_HAT_PRIOR)
        state.n_hat = state.n_hat_source.n_hat  # live-updated alias, not a snapshot
        state.d_est = DHatEstimator(cfg.N, state.n_hat, cfg.Q_HAT_FLOOR, cfg.D_HAT_PRIOR)
    elif cfg.N_D_ESTIMATOR == "mle":
        state.joint_est = JointMLEEstimator(cfg.N, d_prior=cfg.D_HAT_PRIOR, n_prior=cfg.D_HAT_PRIOR)
        state.n_hat = state.joint_est.n_hat
    elif cfg.N_D_ESTIMATOR == "moments":
        state.joint_est = JointMomentsEstimator(cfg.N, d_prior=cfg.D_HAT_PRIOR, n_prior=cfg.D_HAT_PRIOR)
        state.n_hat = state.joint_est.n_hat
    else:
        raise ValueError(f"unknown N_D_ESTIMATOR {cfg.N_D_ESTIMATOR!r}")


def dual_update(cfg: SimConfig, state: SimState, t: int, e_slot: float) -> None:
    """One step of projected subgradient ascent on the dual (Eq. 9).

    The subgradient of the dual at lam is (energy spent - budget), so a slot
    that overspends raises the price and a slot that underspends lowers it,
    floored at zero because the budget constraint is one-sided. e_slot is the
    energy actually spent this slot, which under a failure premium is not a
    multiple of C_ENERGY -- the controller prices what was really consumed,
    not what was nominally probed.

    The diminishing step converges; the constant step does not, and is the
    right choice when the budget itself moves, since a vanishing step cannot
    track a moving target. Both are offered because the paper claims both
    properties in different places.
    """
    step = cfg.DUAL_STEP0 / np.sqrt(t + 1) if cfg.DUAL_STEP_MODE == "sqrt" else cfg.DUAL_STEP0
    state.lam = max(0.0, state.lam + step * (e_slot - dual_target_at(cfg, t)))


def dual_target_at(cfg: SimConfig, t: int) -> float:
    """The energy budget in force at slot t. Constant unless a schedule is set."""
    if not cfg.DUAL_TARGET_SCHEDULE:
        return cfg.DUAL_TARGET
    target = cfg.DUAL_TARGET
    for start, value in cfg.DUAL_TARGET_SCHEDULE:
        if t >= start:
            target = value
        else:
            break
    return target


def _d0_fn_for(state: SimState):
    if state.joint_est is not None:
        return state.joint_est.d_hat
    return state.d_est.d_hat


def run_simulation(
    cfg: SimConfig,
    world: World,
    policy: PolicySpec,
    seed: int,
    checkpoint_slots: list[int] | None = None,
) -> dict:
    """Run one full T_SLOTS simulation. Deterministic in (cfg, world, policy, seed):
    every RNG stream used is derived solely from `seed`, nothing reads process-global
    state (tests/test_engine.py::test_determinism)."""
    rng_arrivals = np.random.default_rng(seed)
    rng_net = np.random.default_rng(seed + 1)
    rng_explore = np.random.default_rng(seed + 2)
    rng_config = np.random.default_rng(seed + 3)

    state = SimState.new(cfg.N)
    state.lam = cfg.DUAL_LAM0 if cfg.DUAL_ONLINE else cfg.LAM
    if cfg.INDEX in ("batch", "batch_cont"):
        # mean requests aggregated behind one fetch, same expression the
        # analytical model uses (analytical.analytical_prediction_period).
        state.m_c = world.RHO / (1.0 - (1.0 - cfg.GAMMA * world.p_pop) ** cfg.C)
    if cfg.INDEX == "batch_cont":
        # arrival groups per duty-cycle period, and which contents are hot
        # enough to still be resident when the later ones arrive (the same
        # top-K-by-demand test analytical._hc_from_Ps uses).
        batches = np.maximum(world.RHO * cfg.T_D / np.maximum(state.m_c, 1e-12), 1.0)
        hot = np.zeros(cfg.N)
        hot[np.argsort(-world.RHO)[: max(cfg.C_H, 0)]] = 1.0
        state.cont_c = 1.0 + hot * (batches - 1.0)

    if policy.info == "learned":
        _setup_learned_estimators(cfg, world, state, rng_config)

    checkpoint_set = set(checkpoint_slots) if checkpoint_slots else set()
    checkpoints = []

    for t in range(cfg.T_SLOTS):
        e_before = state.energy_spent
        arrivals_by_c, new_episode_started = route_arrivals(t, cfg, world, state, rng_arrivals)
        if state.rho_est is not None:
            state.rho_est.observe_slot(arrivals_by_c, new_episode_started)

        if policy.kind == "threshold":
            if policy.info == "oracle":
                rho_arr, n_arr = world.RHO, world.N_LINK
                d0_fn = lambda c: world.D_TRUE[c]  # noqa: E731
                explore = "none"
            else:
                rho_arr = state.rho_est.rho_hat(cfg.PIT_COUNTING)
                n_arr = state.n_hat
                d0_fn = _d0_fn_for(state)
                explore = cfg.EXPLORE
            forward_step_core(
                t, cfg, world, state,
                rho_arr=rho_arr, n_arr=n_arr, d0_fn=d0_fn,
                use_rho_weight=policy.use_rho_weight, explore=explore,
                rng_net=rng_net, rng_explore=rng_explore,
            )
        elif policy.kind == "vanilla":
            forward_step_vanilla(t, cfg, world, state, rng_net)
        elif policy.kind == "nfd":
            forward_step_nfd(t, cfg, world, state, rng_net)
        elif policy.kind == "la":
            forward_step_la(t, cfg, world, state, rng_net, budgeted=policy.budgeted)
        else:
            raise ValueError(f"unknown policy kind {policy.kind!r}")

        expire_cache(t, cfg, state)

        if cfg.DUAL_ONLINE:
            dual_update(cfg, state, t, state.energy_spent - e_before)
        if cfg.DUAL_TRACE_EVERY and t % cfg.DUAL_TRACE_EVERY == 0:
            state.dual_trace.append((t, float(state.lam), state.energy_spent / (t + 1)))

        if (t + 1) in checkpoint_set:
            checkpoints.append((t + 1, _summarize(cfg, state, elapsed=t + 1)))

    out = _summarize(cfg, state)
    if checkpoint_slots:
        out["checkpoints"] = checkpoints
    return out


def calibrate_lambda(
    cfg: SimConfig,
    world: World,
    policy: PolicySpec,
    target_energy: float,
    seed: int = 0,
    lo: float = 0.0,
    hi: float = 50.0,
    iters: int = 12,
) -> float:
    """Bisection search for the LAM that drives `policy`'s mean energy/slot to
    `target_energy` (port of PreFACE_forwarding.ipynb's calibrate_lambda, cell 22).

    Needed because LAM=2.0 is only a *default*, calibrated in the original
    notebook for oracle information; reusing it unmodified for a policy whose
    belief products are systematically smaller/noisier (e.g. the learned
    policy during cold start) silently starves it of its energy budget --
    the threshold rejects almost everything regardless of exploration
    setting, which looks like a learning failure but is actually a threshold
    miscalibration. Every cross-policy comparison in the original notebook
    (proposed vs. FRESH) already goes through exactly this matched-energy
    step; the learned policy needs the same treatment for a fair comparison.
    """
    for _ in range(iters):
        mid = (lo + hi) / 2
        cfg_mid = cfg.with_(LAM=mid)
        e = run_simulation(cfg_mid, world, policy, seed=seed)["mean_energy"]
        if e > target_energy:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _summarize(cfg: SimConfig, state: SimState, elapsed: int | None = None) -> dict:
    elapsed = cfg.T_SLOTS if elapsed is None else elapsed
    n_probes = state.energy_spent / cfg.C_ENERGY if cfg.C_ENERGY > 0 else 0.0
    out = dict(
        SAT=state.served / state.issued if state.issued else float("nan"),
        HR=state.hits / state.issued if state.issued else float("nan"),
        RToF=state.J / state.issued if state.issued else float("nan"),
        J_norm=state.J / state.issued if state.issued else float("nan"),
        mean_energy=state.energy_spent / elapsed,
        issued=state.issued, served=state.served, hits=state.hits,
        energy_spent=state.energy_spent, J=state.J,
        episodes_started=state.episodes_started, episodes_fetched=state.episodes_fetched,
        episodes_expired=state.episodes_expired, episodes_gave_up=state.episodes_gave_up,
        fetch_rate=state.episodes_fetched / state.episodes_started if state.episodes_started else float("nan"),
        giveup_rate=state.episodes_gave_up / state.episodes_started if state.episodes_started else float("nan"),
        expire_rate=state.episodes_expired / state.episodes_started if state.episodes_started else float("nan"),
        energy_efficiency=state.J / state.energy_spent if state.energy_spent > 0 else float("nan"),
        probe_success_rate=state.episodes_fetched / n_probes if n_probes > 0 else float("nan"),
        mean_probes_per_fetch=n_probes / state.episodes_fetched if state.episodes_fetched > 0 else float("nan"),
        issued_by_c=state.issued_by_c.copy(),
        served_by_c=state.served_by_c.copy(),
    )
    if state.is_learned:
        out["fallback_events"] = state.d_est.fallback_events if state.d_est is not None else 0
        out["d_hat"] = (state.joint_est.d_hat_all() if state.joint_est is not None else state.d_est.d_hat_all())
        out["n_hat"] = np.asarray(state.n_hat).copy()
        out["rho_hat_correct"] = state.rho_est.rho_hat("correct")
        out["rho_hat_insertion"] = state.rho_est.rho_hat("insertion")
        out["config_phase_probes"] = state.config_phase_probes
        out["exploration_probes"] = state.exploration_probes
        out["exploration_energy_per_slot"] = state.exploration_probes * cfg.C_ENERGY / elapsed
        out["M_ge_2_achieved"] = state.M_ge_2_achieved.copy()
        out["frac_M_ge_2"] = float(state.M_ge_2_achieved.mean())
    out["lam_final"] = float(state.lam)
    out["mean_delay"] = (state.delay_weighted / state.served) if state.served > 0 else float("nan")
    if state.dual_trace:
        out["dual_trace"] = list(state.dual_trace)
    return out
