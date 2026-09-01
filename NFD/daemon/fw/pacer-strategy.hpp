/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/*
 * PacerStrategy - energy-budgeted, demand-weighted threshold-probing forwarding.
 *
 * The PACER retrieval policy as an NFD forwarding strategy.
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

#ifndef NFD_DAEMON_FW_PACER_STRATEGY_HPP
#define NFD_DAEMON_FW_PACER_STRATEGY_HPP

#include "fw/strategy.hpp"

#include <ndn-cxx/util/signal.hpp>

#include <cstdint>
#include <limits>
#include <map>
#include <unordered_map>

namespace nfd {
namespace fw {

/** \brief PACER: energy-budgeted, demand-weighted threshold-probing forwarding strategy
 *
 *  \see docs/PACER.md for the model this implements, and docs/CORRECTNESS.md for the
 *       semantics that are easy to get wrong when changing it.
 */
class PacerStrategy : public Strategy
{
public:
  explicit
  PacerStrategy(Forwarder& forwarder, const Name& name = getStrategyName());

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
   *        mirroring PacerLuPolicy::SetLinkWeight().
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
  signal::Signal<PacerStrategy, Name> afterRequestArrived;

  /** \brief a probe was actually sent (fig:mcrank's M_c). Fired for every probe that spends
   *         a budget token, confirmed or not. */
  signal::Signal<PacerStrategy, Name> afterProbeSent;

  /** \brief a sent probe resolved; bool is whether it was answered within the slot */
  signal::Signal<PacerStrategy, Name, bool> afterProbeOutcome;

  /** \brief an episode ended: (name, requests aggregated behind it, why, age in slots)
   *
   *  A fetch serves every request that PIT-aggregated behind the episode, not one per Data
   *  packet. ndnSIM's AppDelayTracer
   *  cannot report that (ndn::Consumer keys its per-request bookkeeping by sequence number,
   *  and ConsumerZipfMandelbrot reuses the content index as the sequence number, so two
   *  concurrent requests for one content from one consumer collapse into a single FullDelay
   *  event), so the count is reported from here instead.
   */
  signal::Signal<PacerStrategy, Name, uint64_t, EpisodeEnd, double> afterEpisodeEnded;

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
   *  - the **episode clock** (`episodeStart`), which starts when a request arrives with
   *    nothing cached and no episode already pending, and bounds how long that request is
   *    worth chasing: `remaining = T_D - (t - episodeStart)`.
   *
   *  A request arriving late in a duty-cycle period still gets a full T_D window; measuring
   *  `remaining` from the period boundary instead would abandon it immediately.
   */
  struct NameState
  {
    const OracleInfo* info = nullptr;      ///< cached longest-prefix match (see oracleInfo())
    double belief = 0.0;                   ///< state.belief[c]: P(producer on) this period
    int64_t periodIndex = std::numeric_limits<int64_t>::min();
    bool confirmed = false;                ///< state.period_confirmed[c] (Assumption 3)

    bool episodeActive = false;
    time::nanoseconds episodeStart{0};     ///< state.episode_start[c]
    uint64_t waiting = 0;                  ///< state.waiting[c]
    weak_ptr<pit::Entry> pitEntry;         ///< the aggregating PIT entry, or expired
    bool probeOutstanding = false;         ///< a probe was sent last slot, outcome unresolved

    /// LA only: attempts already spent this duty-cycle period, and which period that was.
    int laStrikes = 0;
    int64_t laStrikesPeriod = std::numeric_limits<int64_t>::min();
  };

  /** \brief which forwarding rule runSlot() applies
   *
   *  PACER is this tree's own policy; LA is the learning-automata baseline the evaluation
   *  compares against, implemented here so that the baseline curve comes from the same
   *  simulator as the curves it is compared with.
   */
  enum class Policy {
    PACER = 0,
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
  /// "LA as published": one attempt per pending episode per duty-cycle period, no
  /// marginal-gain threshold and, deliberately, no energy budget. The published rule has no
  /// representation of one, which is why the LA curve is flat along the energy-budget axis;
  /// capping it here would silently invent a budget-aware baseline the comparison does not
  /// intend.
  Policy m_policy = Policy::PACER;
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

#endif // NFD_DAEMON_FW_PACER_STRATEGY_HPP
