"""The sweep grids, arms and lambda protocol behind each PreFACE.tex figure.

X grids are taken from the released data/*.csv so the regenerated figures plot at exactly
the same abscissae; the lambda protocol is taken from the experiment that produced each file
(named per entry). Changing a grid here changes the figure -- keep it matched to the CSV.
"""

# X grids, from python_code/2026_Forwarding/data/*.csv
# One radio, one transmission per minislot (the system model), so the probe budget is no
# longer a variable: it is 1. The energy axis is the realised-energy target E* in probes per
# minislot, with lambda bisected per (point, arm) to reach it. E* = 1 is the radio's ceiling.
ENERGY_X = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]   # target E*, probes/minislot

# The nominal operating point's energy target. Under the earlier five-probes-per-slot model
# the nominal target was 2.0 of 5; this keeps the same 40% share of the radio's slots.
NOMINAL_ENERGY = 0.4
CACHE_X = [1, 2, 5, 10, 15, 20, 30, 40, 50]          # cache capacity C_H
PRODUCERS_X = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]  # catalogue size N
SKEW_X = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.5]        # Zipf skew s
# exactly the released file's grid -- a sweep that misses one of its X values leaves that row
# holding the reference model's numbers inside an otherwise-ndnSIM curve
GAMMA_X = [0.01, 0.02, 0.03, 0.05, 0.08, 0.12, 0.18]  # per-consumer per-slot rate

# run_supplemental.py::BUDGET_LEVELS -- target *realised* energies, not probe budgets.
# lambda is bisected per (level, arm) to hit each one; the short paper plots tight and slack.
# The earlier 0.5 / 2.0 / 4.9 of a five-probe slot, rescaled to the one-probe minislot.
BUDGET_LEVELS = {"tight": 0.1, "medium": 0.4, "slack": 0.98}

# run_r11_cache_matched.py::TARGET_ENERGY
TARGET_ENERGY_CACHE = NOMINAL_ENERGY

ARMS = ("proposed", "fresh")
# The LA baseline is a third arm on the sweeps that plot Y_la. fig:mcrank has no LA curve.
ARMS_WITH_LA = ("proposed", "fresh", "la")

# figure -> (per-point flag overrides keyed by X, lambda source)
#   "fixed"      -> harness.LAM_FIXED[arm]   (run_r6_analytical.py's E5 calibration)
#   "calibrated" -> lambda.json["<figure>:<X>:<arm>"] (bisected by calibrate.py)
FIGURES = {
    # fig:energy -- sensitivity to the energy budget: lambda bisected per (target, arm). LA has
    # no price, so it runs once per point at its own (radio-limited) energy.
    "energy": dict(xs=ENERGY_X, lam="calibrated", arms=ARMS_WITH_LA,
                   overrides=lambda x: dict(cacheSize=10)),
    # fig:producers -- catalogue size at fixed C_H=10. Energy-matched (2026-10-28): lambda is
    # bisected per (point, arm) to NOMINAL_ENERGY. Under one fixed lambda the arms' realised
    # energies drift apart along the axis (at N = 100, 0.19 against 0.69 probes/minislot), and
    # the curves then compare budgets rather than rules.
    "producers": dict(xs=PRODUCERS_X, lam="calibrated", arms=ARMS_WITH_LA,
                      overrides=lambda x: dict(nProducers=x, cacheSize=10)),
    # the catalogue axis again with the cache held at a fixed fraction, H = 0.2|Prod|, the control
    # that separates catalogue size from cache pressure
    "producers_fixedratio": dict(xs=PRODUCERS_X, lam="calibrated", arms=ARMS_WITH_LA,
                                 overrides=lambda x: dict(nProducers=x, cacheSize=max(1, round(0.2 * x)))),
    # Sec. VII-C's skew control and the demand-rate axis, energy-matched like fig:producers.
    "skew": dict(xs=SKEW_X, lam="calibrated", arms=ARMS_WITH_LA,
                 overrides=lambda x: dict(zipfS=x, cacheSize=10)),
    "gamma": dict(xs=GAMMA_X, lam="calibrated", arms=ARMS_WITH_LA,
                  overrides=lambda x: dict(gamma=x, cacheSize=10)),
    # fig:cache -- cache capacity at matched realised energy, LU retention, lambda per point
    "cache": dict(xs=CACHE_X, lam="calibrated", arms=ARMS_WITH_LA,
                  overrides=lambda x: dict(cacheSize=x, cachePolicy="lu")),
    # fig:cache plots the same axis under both retention rules -- that contrast *is* the
    # coupling claim -- so the LRU variant has to come from ndnSIM too, or half the figure
    # would still be the reference model's.
    "cache_lru": dict(xs=CACHE_X, lam="calibrated", arms=ARMS_WITH_LA,
                      overrides=lambda x: dict(cacheSize=x, cachePolicy="lru")),
    # fig:mcrank -- probes spent per popularity rank at each budget level. The paper plotted an
    # expectation over 300 world redraws (run_supplemental.py::expected_M); this plots the
    # probes ndnSIM actually spends, which is the quantity a packet-level run can report.
    # fig:mcrank averaged over producer populations rather than traffic realisations. This
    # is not a stylistic choice: which contents clear the threshold at a tight budget is fixed
    # by the world's per-producer D_TRUE/N_LINK draw, so it is byte-identical across traffic
    # seeds and no amount of traffic averaging smooths it. The reference has the same problem
    # and solves it the same way -- run_supplemental.py::expected_M averages the admitted M_c
    # over 300 redraws of (D_TRUE, N_LINK) at a lambda calibrated once on the base world.
    "mcrank_worlds": dict(xs=list(BUDGET_LEVELS), lam="calibrated", arms=ARMS,
                          seed_axis="world",
                          overrides=lambda x: dict(cacheSize=10)),
    # the single-world version, kept as the record of what one population looks like
    "mcrank": dict(xs=list(BUDGET_LEVELS), lam="calibrated", arms=ARMS,
                   overrides=lambda x: dict(cacheSize=10)),
}


def arms_of(figure: str):
    """Arms a figure needs. LA is absent from fig:mcrank, which has no LA curve."""
    return FIGURES[figure].get("arms", ARMS)
