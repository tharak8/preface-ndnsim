/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/*
 * PrefaceStrategy - energy-budgeted, demand-weighted threshold-probing forwarding.
 *
 * The PreFACE retrieval policy as an NFD forwarding strategy.
 *
 * The policy is defined on a *discrete-time, per-slot* clock: every slot it (i) resolves
 * the previous slot's probe outcomes, (ii) ranks every pending
 * fetch by a marginal Lagrangian gain (rho * belief * n_i * remaining - lambda * e_bar),
 * (iii) abandons the negative-gain ones outright, and (iv) spends a fixed per-slot probe
 * budget on the highest-gain survivors, in rank order.
 *
 * This file follows that structure directly: runSlot() performs the whole pass, fired once
 * per m_slotInterval. afterReceiveInterest() does no forwarding at all -- it only opens or
 * joins an "episode", because the ranking in (ii) can only be done once every arrival in
 * the slot has been seen. This is a
 * deliberate departure from the usual NFD strategy shape (forward-on-arrival), and it is what
 * makes the demand weighting in Eq. (10) actually do something: with first-come-first-served
 * forwarding, rho_c can only gate the abandon threshold, never the *priority*, so a probe
 * budget is spent on whichever content happened to arrive first rather than on the most
 * valuable content -- see docs/CORRECTNESS.md.
 */

#ifndef NFD_DAEMON_FW_PREFACE_STRATEGY_HPP
#define NFD_DAEMON_FW_PREFACE_STRATEGY_HPP

#include "fw/strategy.hpp"

#include <ndn-cxx/util/signal.hpp>

#include <cstdint>
#include <random>
#include <limits>
#include <map>
#include <unordered_map>

namespace nfd {
namespace fw {

/** \brief PreFACE: energy-budgeted, demand-weighted threshold-probing forwarding strategy
 *
 *  \see docs/PreFACE.md for the model this implements, and docs/CORRECTNESS.md for the
 *       semantics that are easy to get wrong when changing it.
 */
class PrefaceStrategy : public Strategy
{
public:
  explicit
  PrefaceStrategy(Forwarder& forwarder, const Name& name = getStrategyName());

  static const Name&
  getStrategyName();

  /** \brief register producer i's true, oracle-known duty-cycle / link-quality / demand rate
   *         and duty-cycle phase for the content under \p prefix
   *
   *  The oracle-information variants of the policy are handed the producer's true duty cycle,
   *  link quality, demand rate and period boundary directly rather than estimates of them, so
   *  that the decision rule is isolated from estimation error. The scenario that draws the
   *  producer population knows all four exactly and hands them over here.
   *
   *  \param rho  mean arrival rate for this content **per slot**, i.e. C * gamma * p_c.
   *              NOT per second: the gain in runSlot() multiplies rho by a residual freshness
   *              measured in *slots*, so a per-second rho inflates the demand term by
   *              1/slotSeconds (100x at the default 10 ms slot) and makes a calibrated lambda
   *              gate essentially nothing. See docs/CORRECTNESS.md.
   *  \param periodPhase  offset of this producer's duty-cycle boundaries from simulation
   *              time 0, i.e. the producer redraws its on/off state at
   *              periodPhase + k * T_D. Corresponds to world.OFFSET[c] (as
   *              (T_D - OFFSET[c]) mod T_D) and must match the DutyCycleProducer's own
   *              PhaseOffset attribute, or the strategy's belief resets land in the middle
   *              of the producer's real on/off period and Assumption 3 is asserted across a
   *              toggle boundary.
   *  \note longest-prefix match is used when several registrations could apply to a name,
   *        mirroring PrefaceLuPolicy::SetLinkWeight().
   */
  static void
  SetOracleInfo(const Name& prefix, double dutyCycle, double linkQuality, double rho,
                time::nanoseconds periodPhase = time::nanoseconds::zero());

  static void
  ClearOracleInfo();

public: // triggers
  void
  afterReceiveInterest(const Interest& interest, const FaceEndpoint& ingress,
                       const shared_ptr<pit::Entry>& pitEntry) override;

  void
  beforeSatisfyInterest(const Data& data, const FaceEndpoint& ingress,
                        const shared_ptr<pit::Entry>& pitEntry) override;

  /** \brief a request served from the Content Store still counts toward rho_hat
   *
   *  A CS hit never reaches afterReceiveInterest, so without this rho_hat would count only
   *  the requests that miss the store and understate the demand of cached items. Counted
   *  only when the parameters are estimated; the oracle path is unchanged.
   */
  void
  afterContentStoreHit(const Data& data, const FaceEndpoint& ingress,
                       const shared_ptr<pit::Entry>& pitEntry) override;

public: // instrumentation
  /** \brief why an episode ended: fetched, gave up, or expired */
  enum class EpisodeEnd {
    FETCHED = 0,   ///< a probe succeeded; every request aggregated behind it is served
    GAVE_UP = 1,   ///< marginal gain went negative (Eq. 8); requests are unserved
    EXPIRED = 2,   ///< the T_D freshness window ran out; requests are unserved
  };

  /** \brief every request the strategy sees, i.e. every Content Store *miss*
   *
   *  A CS hit never reaches a strategy at all, so (Interests issued - this count) is the
   *  cache hit count -- which is how the scenario derives HR, NFD's CsTracer being a stub in
   *  this ndnSIM release (see results/README.md).
   */
  signal::Signal<PrefaceStrategy, Name> afterRequestArrived;

  /** \brief a probe was actually sent (fig:mcrank's M_c). Fired for every probe that spends
   *         a budget token, confirmed or not. */
  signal::Signal<PrefaceStrategy, Name> afterProbeSent;

  /** \brief a sent probe resolved; bool is whether it was answered within the slot */
  signal::Signal<PrefaceStrategy, Name, bool> afterProbeOutcome;

  /** \brief an episode ended: (name, requests aggregated behind it, why, age in slots since
   *         the episode opened, age in slots of its freshness clock)
   *
   *  The first age is the requests' delay. The second is what the residual freshness of a
   *  fetch is charged against: from the producer's publication at its period start under
   *  the default clock~publication (Eq. rtof), equal to the first under clock~episode.
   *
   *  A fetch serves every request that PIT-aggregated behind the episode, not one per Data
   *  packet. ndnSIM's AppDelayTracer
   *  cannot report that (ndn::Consumer keys its per-request bookkeeping by sequence number,
   *  and ConsumerZipfMandelbrot reuses the content index as the sequence number, so two
   *  concurrent requests for one content from one consumer collapse into a single FullDelay
   *  event), so the count is reported from here instead.
   */
  signal::Signal<PrefaceStrategy, Name, uint64_t, EpisodeEnd, double, double> afterEpisodeEnded;

private:
  /** \brief one producer's true parameters, as handed to the policy under oracle info */
  struct OracleInfo
  {
    double dutyCycle = 0.7;        ///< world.D_TRUE[c]
    double linkQuality = 0.8;      ///< world.N_LINK[c]
    double rho = 0.2;              ///< world.RHO[c], per slot
    time::nanoseconds phase{0};    ///< duty-cycle boundary offset (world.OFFSET[c])
  };

  /** \brief per-content state, keyed by the Interest name
   *
   *  Two independent clocks -- conflating them is a real bug (see docs/CORRECTNESS.md):
   *
   *  - the **duty-cycle / belief clock** (`periodIndex`), on which `belief` resets to the
   *    producer's true duty cycle and `confirmed` clears. Phase-locked to that producer's own
   *    toggle schedule.
   *  - the **freshness clock** (`clockStart`), from which an episode's residual freshness is
   *    counted: `remaining = T_D - (t - clockStart)`, which is both the value a success is
   *    credited in the gain and the episode's deadline. Under the default clock~publication
   *    it starts at the producer's publication, the start of its current duty-cycle period
   *    (Eq. rtof), so a request arriving late in a period is worth, and may be chased for,
   *    only what is left of that period. Under clock~episode it starts when the episode
   *    opens, the behaviour before 2026-10-28, which gives every episode a full T_D window.
   *
   *  `episodeStart`, when a request arrived with nothing cached and no episode pending, is
   *  kept for the requests' delay and for oldest-first ordering.
   */
  struct NameState
  {
    const OracleInfo* info = nullptr;      ///< cached longest-prefix match (see oracleInfo())
    double belief = 0.0;                   ///< state.belief[c]: P(producer on) this period
    int64_t periodIndex = std::numeric_limits<int64_t>::min();
    bool confirmed = false;                ///< state.period_confirmed[c] (Assumption 3)

    bool episodeActive = false;
    time::nanoseconds episodeStart{0};     ///< state.episode_start[c]
    time::nanoseconds clockStart{0};       ///< state.clock_start[c]: where freshness counts from
    uint64_t waiting = 0;                  ///< state.waiting[c]
    weak_ptr<pit::Entry> pitEntry;         ///< the aggregating PIT entry, or expired
    bool probeOutstanding = false;         ///< a probe was sent last slot, outcome unresolved

    /// LA only: attempts already spent this duty-cycle period, and which period that was.
    int laStrikes = 0;
    int64_t laStrikesPeriod = std::numeric_limits<int64_t>::min();

    // ---- Section VII's online estimators. Unused unless `estimated~1` is set. ----
    /// n_hat: the post-confirmation subsample of eq. (7). After a period's first success the
    /// producer is known awake, so a further probe that period succeeds exactly when the link
    /// delivers -- these are the only clean Bernoulli(n_i) trials available.
    uint64_t nTrials = 0, nSuccesses = 0;
    /// Was the probe now outstanding sent *after* this period was already confirmed? Decided
    /// at send time, because the outcome itself may confirm the period.
    bool probePostConfirmed = false;
    /// d_hat: eq. (8) inverts E[Z] = d(1-(1-n)^M) over periods in which any probe was spent.
    /// M is the policy's own choice, which is why Remark 8 calls the precision endogenous.
    uint64_t dPeriods = 0, dAnswered = 0, dProbeTotal = 0;
    std::vector<uint64_t> dPeriodsByM;   // periods that spent M probes, by M (Eq. dhat)
    uint32_t probesThisPeriod = 0;
    bool answeredThisPeriod = false;
    /// Joint (w, n) estimate by EM over each period's record (Section VIII): the index of the
    /// answering probe in an answered period, or the number of probes in an unanswered one.
    /// The duty state is fixed over a period, so every probe up to the answer was sent to an
    /// awake producer; this is what lets n_hat learn when no probe follows a success (an
    /// infinite CS never re-fetches). The clean post-confirmation trials enter as well.
    uint32_t firstAnswerK = 0;           ///< probe index of this period's first answer, 0 if none
    uint64_t emAnswered = 0, emAnswerKSum = 0;
    std::vector<uint64_t> emUnansweredByJ;   ///< unanswered periods with j probes, by j
    double linkEm = -1.0;                ///< cached EM estimate, < 0 until one exists
    /// rho_hat: every Interest, *including* those PIT-aggregated onto an open episode.
    /// Counting PIT insertions instead measures 1-(1-gamma p_c)^C and understates demand by
    /// the factor m_c -- 49% for the head item here.
    uint64_t arrivals = 0;
  };

  /** \brief which forwarding rule runSlot() applies
   *
   *  PreFACE is this tree's own policy; LA is the learning-automata baseline the evaluation
   *  compares against, implemented here so that the baseline curve comes from the same
   *  simulator as the curves it is compared with.
   */
  enum class Policy {
    PreFACE = 0,
    LA = 1,
  };

  void
  processParams(const PartialName& parsed);

  const OracleInfo&
  oracleInfo(const Name& name) const;

  NameState&
  getOrCreateState(const Name& name);

  /** \brief roll the belief clock over if the producer has entered a new duty-cycle period,
   *         redrawing the prior and clearing "confirmed" */
  void
  refreshPeriod(NameState& state, time::nanoseconds now);

  /** \brief `T_D - (t - episodeStart)`, in slots */
  double
  remainingSlots(const NameState& state, time::nanoseconds now) const;

  /** \brief n_hat from the post-confirmation subsample, eq. (7); the configured fallback
   *         until the subsample exists */
  double
  estLink(const NameState& state) const;

  /** \brief d_hat by inverting eq. (8), floored at m_beliefFloor and capped at 1 */
  double
  estDuty(const NameState& state) const;

  /** \brief rho_hat: arrivals per elapsed slot */
  double
  estRho(const NameState& state) const;

  /** \brief fold the closing period into the d_hat accumulators (called on rollover) */
  void
  closePeriod(NameState& state);

  /** \brief EM for the joint maximum-likelihood (w, n) of one producer; caches n in linkEm */
  void
  updateLinkEm(NameState& state) const;

  /** \brief one step of the projected dual descent that maintains lambda from realized
   *         energy, run once per slot when a target is configured */
  void
  updatePrice(size_t probesThisSlot);

  /** \brief one slot of the policy: resolve outcomes, expire, rank, abandon, probe */
  void
  runSlot();

  /** \brief one slot of the LA baseline's one-attempt-per-period rule */
  void
  runSlotLa(time::nanoseconds now);

  /** \brief send one probe for \p name, refreshing the Nonce so the producer's own forwarder
   *         does not discard it as a duplicate */
  bool
  sendProbe(const Name& name, NameState& state);

  void
  endEpisode(const Name& name, NameState& state, EpisodeEnd why, time::nanoseconds now);

  static std::map<Name, OracleInfo>&
  getOracleInfoMap();

private:
  std::unordered_map<Name, NameState> m_state;

  // Eq. 7/8 parameters (URI-configurable; see processParams)
  size_t m_probeBudget = 5;         ///< PROBE_BUDGET = B / C_ENERGY: probes per slot
  double m_probeCost = 1.0;         ///< C_ENERGY. e_bar collapses to this exactly when a
                                    ///< failed probe costs the same as a successful one; the
                                    ///< failure premium is not otherwise implemented here.
  double m_lambda = 2.0;            ///< LAM: Lagrange shadow price
  double m_linkEstimate = 0.8;      ///< fallback n_i when SetOracleInfo() was never called
  double m_initialBelief = 0.7;     ///< fallback D_TRUE prior when SetOracleInfo() was never called
  bool m_demandWeighted = true;     ///< the FRESH comparator sets this false
  /// clock~publication (default): freshness counts from the producer's period start, as the
  /// system model defines it; clock~episode: from the episode's first request (legacy).
  bool m_publicationClock = true;
  /// "LA as published": one attempt per pending episode per duty-cycle period and no
  /// marginal-gain threshold. The published rule has no energy price, but it does share the
  /// router's one radio: the per-slot probe budget (one transmission per minislot in the
  /// system model) is spent on the oldest eligible episodes first.
  Policy m_policy = Policy::PreFACE;

  // ---- Section VII: run on estimates rather than on registered oracle values ----
  bool m_estimated = false;         ///< estimated~1 switches the rule onto its own estimates
  /// Remark 9's first remedy: floor the belief so an early underestimate cannot make itself
  /// permanent by withholding the probes that would correct it.
  double m_beliefFloor = 0.0;
  /// Remark 9's second remedy: probe an item the threshold would abandon, with this
  /// probability, so that periods with M >= 2 keep occurring and (d,n) stay identifiable.
  double m_explore = 0.0;
  /// Remark 9's third remedy, priced rather than forced. A producer whose duty-cycle estimate
  /// rests on few observed periods carries an information bonus in the gain, worth
  /// m_coverage * lambda * e_p / (1 + periods observed). At m_coverage = 1 a never-observed
  /// producer is admitted at exactly zero net gain: it clears the bar but wins nothing, so it
  /// takes a slot only when nothing better wants one. The probe still spends a budget token
  /// and still passes through the ranking, so the cost lands in realized energy and the
  /// comparison stays at matched energy -- which a forced floor cannot do, since its probes
  /// bypass the admission test and leave the multiplier authority over only what is left.
  double m_coverage = 0.0;
  /// Projected dual descent on the realized energy deficit. Inactive at m_dualStep = 0, which
  /// is the fixed-price mode every oracle sweep runs in.
  double m_dualStep = 0.0;
  double m_dualTarget = 0.0;        ///< probes/slot the controller drives realized energy to
  uint64_t m_slotsElapsed = 0;      ///< denominator for rho_hat, and the dual step's clock
  /// Drawn from ndn-cxx's engine, which ndnSIM seeds from ns-3's RngRun, so exploration is
  /// reproducible under --rngRun like every other random draw in a run.
  mutable std::uniform_real_distribution<double> m_uniform{0.0, 1.0};
  /// what oracleInfo() returns for a name SetOracleInfo() was never called for. Per instance,
  /// not a shared static: two strategy instances can be configured differently.
  OracleInfo m_fallbackInfo;

  time::nanoseconds m_slotInterval = time::seconds(1);  ///< one model slot, in real time
  time::nanoseconds m_dutyPeriod = time::seconds(1);    ///< T_D, in real time
  /// how far into each slot runSlot() fires. Must be long enough for the slot's arrivals to
  /// have reached the router (one link delay) and short enough to leave a probe round trip
  /// before the next slot, so a probe sent this slot resolves as success/failure *within* the
  /// slot, as the per-slot model requires.
  time::nanoseconds m_slotOffset{0};
  bool m_slotOffsetExplicit = false;

  scheduler::ScopedEventId m_slotEvent;
};

} // namespace fw
} // namespace nfd

#endif // NFD_DAEMON_FW_PREFACE_STRATEGY_HPP
