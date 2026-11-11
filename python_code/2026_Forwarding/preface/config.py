"""Simulation configuration.

Two canonical suites are provided as factory functions (`forwarding_suite`,
`caching_suite`) matching the task spec's Part 2 parameter blocks exactly.
Everything else (learning flags, exploration, estimator knobs) defaults to
values documented inline; individual experiments override what they sweep.
"""
from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class SimConfig:
    # --- world / demand (Eqs. 1-4) ---
    N: int
    C: int
    GAMMA: float
    S: float
    T_D: int                # content lifetime AND (Part 1.2) duty-cycle period length
    C_ENERGY: float
    B: float
    LAM: float
    C_H: int
    T_SLOTS: int

    D_LOW: float = 0.3
    D_HIGH: float = 0.9
    N_LINK_LOW: float = 0.5
    N_LINK_HIGH: float = 0.95
    N_LINK_BIMODAL: bool = False   # caching suite: two ramps meeting at the midpoint (matches PreFACE_caching2)
    R_D: int | None = None         # caching suite's residual-freshness cap for *cached* copies; None -> use T_D
    FRESHNESS_CLOCK: str = "publication"  # where an episode's freshness clock starts. "publication":
                                    # the producer's period start, as Eq. (rtof) defines it -- the
                                    # decision value, the freshness credited, the episode's deadline and
                                    # the cached copy's birth all count from it. "episode": the slot of the
                                    # episode's first request, the pre-2026-10-28 behaviour, kept so the
                                    # archived results reproduce.

    # --- estimation (Part 1) ---
    CONFIG_PROBES: int = 0         # m: per-producer probes in the held-awake configuration phase (1.1).
                                    # Default 0: N_D_ESTIMATOR="postsuccess" (the default) needs no held-awake
                                    # phase at all -- n_i comes for free from post-success re-acquisition
                                    # probes (Change 2C). Set >0 only to exercise N_D_ESTIMATOR="config_phase"
                                    # for comparison; its probes are then charged against energy_spent (Change 2).
    RHO_WINDOW: int = 0            # 0 = growing window (sample mean); >0 = EWMA with this effective window
    PIT_COUNTING: str = "correct"  # "correct" (interests_all) | "insertion" (pit_insertions) -- feeds rho_hat used by the learned policy (E3)
    Q_HAT_FLOOR: float = 0.05      # 1.2: below this, d_hat estimate for a producer is too noisy -> fall back to prior
    D_HAT_PRIOR: float = 0.5       # uninformative prior for d_hat (and cold-start belief) before any period observed
    N_D_ESTIMATOR: str = "postsuccess"  # "config_phase" | "mle" | "moments" | "postsuccess" -- which estimator
                                    # supplies n_hat/d_hat to the learned policy (Change 2). "postsuccess" is the
                                    # recommended default: n_hat from clean post-confirmation Bernoulli(n_i)
                                    # trials (needs Change 1's period-held state to be valid at all), d_hat via
                                    # the existing DHatEstimator machinery fed by that live n_hat. "mle"/"moments"
                                    # estimate d and n jointly from (M, k) period records with no held-awake
                                    # phase either; "config_phase" is the pre-audit behavior, kept for comparison.

    # --- retention (Eq. 11 / Sec. VII) ---
    RETENTION: str = "lru"         # "lru" | "lu" | "calu" | "lfu" | "luf" | "cfpc".
                                    # "cfpc" is Amadeo et al.'s Caching Fresh
                                    # and Popular Contents, ported from that
                                    # paper's Section III: EWMA popularity per
                                    # content against an EWMA of the mean
                                    # request count, a freshness gate against
                                    # an EWMA of the mean FreshnessPeriod, and
                                    # LRU replacement.
                                    # DEFAULT IS "lru" ON PURPOSE: both PreFACE_forwarding.ipynb (cell 10,
                                    # "popularity-freshness retention / Eq. 11; swapped for a plain
                                    # recency-based baseline") and this port's original _admit_to_cache
                                    # evict by recency with unconditional admission, so every number in
                                    # results_learning_v2/ was produced under LRU, NOT under the paper's
                                    # U_c rule. Keeping "lru" as the default preserves that baseline
                                    # exactly (bit-for-bit); "lu"/"calu" enable Eq. 11 with alpha=0/1 and
                                    # conditional admission, "lfu" the frequency baseline. See
                                    # experiments/run_r5_retention.py for the head-to-head.
    # --- online dual control (Eq. 9 / Algorithm 2) ---
    DUAL_ONLINE: bool = False      # False: LAM is a constant for the whole run, set either by hand
                                    # or by the offline bisection in calibrate_lambda -- which is what
                                    # every sweep in this codebase has always done, and what the
                                    # paper's numbers rest on. True: LAM is a *state variable*,
                                    # updated every slot by projected subgradient ascent on the dual
                                    #   lam <- [lam + step_t (e_t - DUAL_TARGET)]_+
                                    # with e_t the energy actually spent in slot t. This is the
                                    # controller Eq. (9) describes and Section VII advertises; before
                                    # this flag existed there was no online price anywhere in the
                                    # simulator, only offline calibration by bisection or by an outer
                                    # subgradient loop over whole runs.
    DUAL_TARGET: float = 2.0       # target mean energy per slot the controller drives towards.
    DUAL_TARGET_SCHEDULE: tuple = ()  # optional ((start_slot, target), ...), ascending by slot, for a
                                    # budget that moves mid-run -- an operator re-provisioning against
                                    # a battery-lifetime target. Empty means DUAL_TARGET throughout.
                                    # Tracking a moving budget is the property Section XI-B claims and
                                    # the one the offline bisection structurally cannot demonstrate,
                                    # since it needs a whole completed run to evaluate one price.
    DUAL_LAM0: float = 0.5         # initial price. Deliberately far from the calibrated optimum so
                                    # the convergence figure shows the controller doing work.
    DUAL_STEP0: float = 0.05       # base step size.
    DUAL_STEP_MODE: str = "sqrt"   # "sqrt": step_t = DUAL_STEP0/sqrt(t+1) -- diminishing, the classic
                                    # stochastic-approximation choice, converges to a fixed price.
                                    # "const": step_t = DUAL_STEP0 -- does not converge in the limit
                                    # but *tracks* a budget that moves, which is the regime an
                                    # operator actually runs in and the one Section XI-B claims.
    DUAL_TRACE_EVERY: int = 0      # >0: record (t, lam, mean energy so far) every this many slots,
                                    # returned under "dual_trace". 0 disables (no bookkeeping cost).

    PRICE_PREMIUM: bool = True     # whether the *decision rule* knows about E_FAIL_RATIO.
                                    # True: a probe is priced at its expected energy
                                    # e_bar_i = d_i n_i e^R + (1-d_i n_i) e^N, so a long-shot
                                    # probe must clear nearly the full failure cost (Remark 2
                                    # promoted into Eq. 6). False: the rule prices every probe
                                    # at e^R as Eq. (6) does, while the accounting still charges
                                    # the premium -- i.e. premium-charged but premium-blind.
                                    # The pair isolates how much of the effect is the cost model
                                    # and how much is the policy responding to it. Irrelevant
                                    # when E_FAIL_RATIO=1.0, where the two coincide exactly.
    E_FAIL_RATIO: float = 1.0      # energy of a failed probe relative to a successful one.
                                    # 1.0 is the outcome-independent model of Eq. (6) (transmit
                                    # cost only). >1 charges the listen/timeout a failure incurs,
                                    # which the persistence-based policy pays disproportionately:
                                    # referee M4's sensitivity axis.
    INDEX: str = "rho"             # "rho" | "pending". The admission index (10) credits a
                                    # probe with rho_c, the arrival *rate*, whereas a successful
                                    # fetch serves every request accumulated behind c. "pending"
                                    # substitutes that live count (the router already keeps it in
                                    # the PIT), which is the sharper index Section X-M's envelope
                                    # decomposition points at. Default "rho" = the paper's Eq. (10).
    RETX_BACKOFF: bool = False     # NFD BestRoute as actually configured:
                                    # the suppression interval starts at
                                    # RETX_INTERVAL and multiplies by
                                    # RETX_MULT after each retransmission of
                                    # the same Interest, capped at RETX_MAX.
                                    # NFD's defaults are 10 ms initial, x2,
                                    # 250 ms cap; with one slot = one retrieval
                                    # round trip (~10 ms) that is 1, 2, 25.
                                    # False = one fixed interval, which is the
                                    # form used to trace the strategy's
                                    # energy/service frontier.
    RETX_MULT: float = 2.0
    RETX_MAX: int = 25
    RETX_INTERVAL: int = 1         # NFD BestRoute/ASF baseline: minimum slots
                                    # between retransmissions of one Interest.
                                    # 1 = retransmit every slot until the
                                    # lifetime expires; larger values suppress
                                    # more and spend less. This is the knob the
                                    # strategy is energy-matched on, since it
                                    # has no price to calibrate.
    RHO_FLOOR: float = 0.0         # fairness knob (Sec. X-O): the forwarding gain uses
                                    # max(rho_c, RHO_FLOOR * mean(rho)) in place of rho_c, so
                                    # RHO_FLOOR=0 is the unmodified rule and large values approach
                                    # demand-agnostic FRESH. Applied by constructing the policy's
                                    # rho vector, not by changing demand.

    # --- exploration (Part 1.4) ---
    EXPLORE: str = "none"          # "none" | "floor" | "epsilon" | "identify" (Change 3: targets M<2 producers)
    D_MIN: float = 0.05            # floor variant: belief used in the admission test is clamped to >= D_MIN (spec default)
    EPS_A: float = 5.0             # epsilon variant: eps_t = min(1, a/(b+t)), rolled independently per probe slot;
    EPS_B: float = 100.0           # chosen so expected total exploration probes over a 20k-slot horizon is a
                                    # multiple of N -- not spec-mandated (unlike D_MIN), so tuned for coverage

    @property
    def PROBE_BUDGET(self) -> int:
        return max(1, int(self.B / self.C_ENERGY))

    @property
    def residual_cap(self) -> int:
        return self.T_D if self.R_D is None else self.R_D

    def with_(self, **kwargs) -> "SimConfig":
        return replace(self, **kwargs)


def forwarding_suite(**overrides) -> SimConfig:
    """N=50, C=200, GAMMA=0.05, S=0.8, T_D=40, C_ENERGY=1.0, B=5.0, C_H=10 (Part 2)."""
    cfg = SimConfig(
        N=50, C=200, GAMMA=0.05, S=0.8, T_D=40,
        C_ENERGY=1.0, B=5.0, LAM=2.0, C_H=10, T_SLOTS=20_000,
        D_LOW=0.3, D_HIGH=0.9, N_LINK_LOW=0.5, N_LINK_HIGH=0.95,
    )
    return cfg.with_(**overrides) if overrides else cfg


def caching_suite(**overrides) -> SimConfig:
    """N=100, C=50, GAMMA=0.02, S=0.8, T_D=20, R_D=200, C_ENERGY=1.0, B=50.0,
    LAM=2.0, C_H=6, T_SLOTS=20000, N_LINK in [0.01,0.8], D in [0.5,0.5] (Part 2)."""
    cfg = SimConfig(
        N=100, C=50, GAMMA=0.02, S=0.8, T_D=20,
        C_ENERGY=1.0, B=50.0, LAM=2.0, C_H=6, T_SLOTS=20_000,
        R_D=200, D_LOW=0.5, D_HIGH=0.5,
        N_LINK_LOW=0.01, N_LINK_HIGH=0.8, N_LINK_BIMODAL=True,
    )
    return cfg.with_(**overrides) if overrides else cfg
