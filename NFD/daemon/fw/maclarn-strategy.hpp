/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/*
 * MaclarnStrategy - energy-budgeted, demand-weighted threshold-probing forwarding.
 *
 * Ports the "MACLaRN" retrieval policy from python_code/MACLaRN_forwarding.ipynb into an NFD
 * forwarding strategy: pending fetches are ranked by a marginal Lagrangian gain
 * (rate * belief * remaining-freshness - lambda * probe-cost); negative-gain fetches are
 * abandoned immediately, the rest compete for a fixed per-slot probe budget (a token bucket),
 * and a failed probe applies a Bayesian belief-decay update. This file is part of the ndnSIM
 * MACLaRN example; it follows the structure of asf-strategy.hpp/best-route-strategy.hpp.
 */

#ifndef NFD_DAEMON_FW_MACLARN_STRATEGY_HPP
#define NFD_DAEMON_FW_MACLARN_STRATEGY_HPP

#include "fw/strategy.hpp"

#include <ndn-cxx/util/signal.hpp>

#include <map>
#include <unordered_map>

namespace nfd {
namespace fw {

/** \brief MACLaRN: energy-budgeted, demand-weighted threshold-probing forwarding strategy
 *
 *  \see python_code/2026_Forwarding/pacer/engine.py (the actual reference this ports --
 *       python_code/MACLaRN_forwarding.ipynb and python_code/sim.py are an earlier, simpler
 *       draft of the same model and no longer authoritative)
 */
class MaclarnStrategy : public Strategy
{
public:
  explicit
  MaclarnStrategy(Forwarder& forwarder, const Name& name = getStrategyName());

  static const Name&
  getStrategyName();

  /** \brief register producer i's true, oracle-known duty-cycle/link-quality/demand for the
   *         content under \p prefix -- pacer/engine.py's ORACLE and FRESH policies
   *         (run_simulation's `info == "oracle"` branch) are given world.D_TRUE[c],
   *         world.N_LINK[c] and world.RHO[c] directly, not estimates of them; a real
   *         forwarder can't observe D_TRUE/N_LINK directly either, but the ndnSIM scenario
   *         script *building* the world already knows the exact values it drew (see
   *         ndn-maclarn-contention.cpp), so it can hand them to the strategy the same way
   *         pacer/engine.py's run_simulation() does, keeping the "oracle" comparison honest
   *         instead of quietly becoming pacer's separate "learned" info source. Unregistered
   *         names fall back to m_initialBelief/m_linkEstimate/a period-based rho guess, so a
   *         scenario that never calls this still runs (just not as oracle-faithful).
   *  \note longest-prefix match is used when several registrations could apply to a name,
   *        mirroring MaclarnLuPolicy::SetLinkWeight().
   */
  static void
  SetOracleInfo(const Name& prefix, double dutyCycle, double linkQuality, double rho);

  static void
  ClearOracleInfo();

public: // triggers
  void
  afterReceiveInterest(const Interest& interest, const FaceEndpoint& ingress,
                       const shared_ptr<pit::Entry>& pitEntry) override;

  void
  beforeSatisfyInterest(const Data& data, const FaceEndpoint& ingress,
                        const shared_ptr<pit::Entry>& pitEntry) override;

public: // instrumentation, for EnergyTracer (see utils/energy-tracer.hpp) to attribute router
        // radio energy to answered vs. unanswered probes -- not part of the forwarding logic
        // itself. Fired only for actual probes (afterReceiveInterest's !confirmed branch), not
        // for already-confirmed forwards, matching the "probes issued" metric.
  signal::Signal<MaclarnStrategy, Name> afterProbeSent;
  signal::Signal<MaclarnStrategy, Name, bool> afterProbeOutcome; // bool: answered

private:
  /** \brief per-content-name belief state, keyed by the Interest name
   *
   *  `belief` is engine.py's `state.belief[c]`: P(producer on) for the current duty-cycle
   *  period, reset to the oracle's true D_TRUE[c] (via SetOracleInfo(), or m_initialBelief if
   *  unregistered) at each period transition and Bayesian-updated (Eq. 2, belief_update()) on
   *  each failed probe. It is *not* a combined success-probability estimate -- n_i enters the
   *  gain and the belief update as its own factor, separately, matching forward_step_core().
   */
  struct NameState
  {
    double belief;
    time::steady_clock::TimePoint periodStart;
    time::steady_clock::TimePoint confirmedUntil;
    scheduler::EventId timeoutEvent;
  };

  struct OracleInfo
  {
    double dutyCycle;
    double linkQuality;
    double rho;
  };

  void
  processParams(const PartialName& parsed);

  NameState&
  getOrCreateState(const Name& name);

  void
  refreshPeriod(const Name& name, NameState& state, time::steady_clock::TimePoint now);

  double
  remainingFreshness(const NameState& state, time::steady_clock::TimePoint now) const;

  void
  onProbeTimeout(const Name& name);

  void
  replenishTokens();

  // instance method (not static) so unregistered names can fall back to this instance's
  // m_initialBelief/m_linkEstimate rather than a hardcoded neutral constant
  OracleInfo
  oracleInfo(const Name& name) const;

  static std::map<Name, OracleInfo>&
  getOracleInfoMap();

private:
  std::unordered_map<Name, NameState> m_state;

  // Eq. 8/11 parameters (URI-configurable; see processParams)
  size_t m_probeBudget = 5;         // PROBE_BUDGET: probes/slot the single radio can afford
  double m_probeCost = 1.0;         // C_ENERGY: energy cost per probe (e_bar reduces to this
                                     // exactly at engine.py's default E_FAIL_RATIO=1.0/
                                     // PRICE_PREMIUM's outcome-independent case; the failure
                                     // premium is not otherwise implemented here, see FINDINGS)
  double m_lambda = 2.0;            // LAM: Lagrange shadow price
  double m_linkEstimate = 0.8;      // fallback n_i for names with no SetOracleInfo() registration
  double m_initialBelief = 0.7;     // fallback D_TRUE-prior for names with no SetOracleInfo()
  time::nanoseconds m_slotInterval = time::seconds(1); // engine.py's discrete "slot": the probe
                                     // token bucket (Eq. 7) refills every m_slotInterval, matching
                                     // PROBE_BUDGET being spent/replenished once per slot in
                                     // forward_step_core's per-slot loop.
  time::nanoseconds m_dutyPeriod = time::seconds(1);    // T_D: freshness/duty-cycle period length,
                                     // i.e. T_D slots (belief resets and confirmedUntil are on this
                                     // clock, not m_slotInterval's -- see refreshPeriod()). Defaults
                                     // to m_slotInterval (T_D=1 slot) when "period~" isn't given,
                                     // matching every scenario written before this field existed.
  bool m_demandWeighted = true;     // FRESH (engine.py's use_rho_weight=False) sets this false
                                     // to force the demand term (oracleInfo(name).rho) to 1.0

  size_t m_tokens = 0;              // current token-bucket level
};

} // namespace fw
} // namespace nfd

#endif // NFD_DAEMON_FW_MACLARN_STRATEGY_HPP
