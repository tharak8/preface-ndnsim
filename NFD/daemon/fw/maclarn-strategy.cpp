/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/*
 * MaclarnStrategy - see maclarn-strategy.hpp for the model this ports.
 */

#include "maclarn-strategy.hpp"
#include "algorithm.hpp"
#include "common/global.hpp"
#include "common/logger.hpp"

#include <cmath>

namespace nfd {
namespace fw {

NFD_LOG_INIT(MaclarnStrategy);
NFD_REGISTER_STRATEGY(MaclarnStrategy);

static double
toSeconds(time::nanoseconds d)
{
  return static_cast<double>(d.count()) / 1e9;
}

std::map<Name, MaclarnStrategy::OracleInfo>&
MaclarnStrategy::getOracleInfoMap()
{
  static std::map<Name, OracleInfo> info;
  return info;
}

void
MaclarnStrategy::SetOracleInfo(const Name& prefix, double dutyCycle, double linkQuality, double rho)
{
  getOracleInfoMap()[prefix] = OracleInfo{dutyCycle, linkQuality, rho};
}

void
MaclarnStrategy::ClearOracleInfo()
{
  getOracleInfoMap().clear();
}

MaclarnStrategy::MaclarnStrategy(Forwarder& forwarder, const Name& name)
  : Strategy(forwarder)
{
  ParsedInstanceName parsed = parseInstanceName(name);
  if (!parsed.parameters.empty()) {
    processParams(parsed.parameters);
  }

  if (parsed.version && *parsed.version != getStrategyName()[-1].toVersion()) {
    NDN_THROW(std::invalid_argument(
      "MaclarnStrategy does not support version " + to_string(*parsed.version)));
  }
  this->setInstanceName(makeInstanceName(name, getStrategyName()));

  m_tokens = m_probeBudget;
  getScheduler().schedule(m_slotInterval, [this] { replenishTokens(); });

  NFD_LOG_DEBUG("probe-budget=" << m_probeBudget << " probe-cost=" << m_probeCost
                << " lambda=" << m_lambda << " slot-duration=" << m_slotInterval
                << " period=" << m_dutyPeriod << " link-estimate=" << m_linkEstimate);
}

const Name&
MaclarnStrategy::getStrategyName()
{
  static const auto strategyName = Name("/localhost/nfd/strategy/maclarn").appendVersion(1);
  return strategyName;
}

static std::string
getParamString(const std::string& param, const std::string& value)
{
  if (value.empty()) {
    NDN_THROW(std::invalid_argument("Value of " + param + " must not be empty"));
  }
  return value;
}

void
MaclarnStrategy::processParams(const PartialName& parsed)
{
  bool periodExplicit = false;
  for (const auto& component : parsed) {
    std::string parsedStr(reinterpret_cast<const char*>(component.value()), component.value_size());
    auto n = parsedStr.find("~");
    if (n == std::string::npos) {
      NDN_THROW(std::invalid_argument("Format is <parameter>~<value>"));
    }

    auto f = parsedStr.substr(0, n);
    auto s = getParamString(f, parsedStr.substr(n + 1));
    try {
      if (f == "probe-budget") {
        m_probeBudget = boost::lexical_cast<size_t>(s);
      }
      else if (f == "probe-cost") {
        m_probeCost = boost::lexical_cast<double>(s);
      }
      else if (f == "lambda") {
        m_lambda = boost::lexical_cast<double>(s);
      }
      else if (f == "link-estimate") {
        m_linkEstimate = boost::lexical_cast<double>(s);
      }
      else if (f == "initial-belief") {
        m_initialBelief = boost::lexical_cast<double>(s);
      }
      else if (f == "slot-duration") {
        m_slotInterval = time::milliseconds(boost::lexical_cast<int64_t>(s));
      }
      else if (f == "period") {
        m_dutyPeriod = time::milliseconds(boost::lexical_cast<int64_t>(s));
        periodExplicit = true;
      }
      else if (f == "demand-weighted") {
        m_demandWeighted = boost::lexical_cast<bool>(s);
      }
      else {
        NDN_THROW(std::invalid_argument(
          "Parameter should be one of probe-budget, probe-cost, lambda, link-estimate, "
          "initial-belief, slot-duration, period, demand-weighted"));
      }
    }
    catch (const boost::bad_lexical_cast&) {
      NDN_THROW(std::invalid_argument("Invalid value for " + f + ": " + s));
    }
  }
  if (!periodExplicit) {
    // No "period~" given: T_D=1 slot, i.e. duty-cycle/freshness period == the slot interval --
    // matches every scenario written before this field existed (ndn-maclarn-contention.cpp's
    // "slot-duration~" was, and still is, the whole duty-cycle period).
    m_dutyPeriod = m_slotInterval;
  }
}

MaclarnStrategy::OracleInfo
MaclarnStrategy::oracleInfo(const Name& name) const
{
  const OracleInfo* best = nullptr;
  size_t bestLen = 0;
  for (const auto& kv : getOracleInfoMap()) {
    if (kv.first.isPrefixOf(name) && (best == nullptr || kv.first.size() >= bestLen)) {
      best = &kv.second;
      bestLen = kv.first.size();
    }
  }
  if (best != nullptr) {
    return *best;
  }
  // No SetOracleInfo() registration for this name: fall back to this instance's flat
  // defaults, matching the pre-oracle-info behavior exactly (m_initialBelief, m_linkEstimate,
  // rho = 1/period -- engine.py's ORACLE has no equivalent fallback since world.RHO/D_TRUE/
  // N_LINK are always fully populated, but a real forwarder that isn't told the world's
  // parameters has to assume something).
  return OracleInfo{m_initialBelief, m_linkEstimate, 1.0 / toSeconds(m_dutyPeriod)};
}

MaclarnStrategy::NameState&
MaclarnStrategy::getOrCreateState(const Name& name)
{
  auto it = m_state.find(name);
  if (it != m_state.end()) {
    return it->second;
  }

  auto now = time::steady_clock::now();
  NameState state;
  state.belief = oracleInfo(name).dutyCycle; // engine.py's d0_fn for oracle info: world.D_TRUE[c]
  state.periodStart = now;
  state.confirmedUntil = time::steady_clock::TimePoint::min();

  auto result = m_state.emplace(name, std::move(state));
  return result.first->second;
}

void
MaclarnStrategy::refreshPeriod(const Name& name, NameState& state, time::steady_clock::TimePoint now)
{
  auto elapsed = now - state.periodStart;
  if (elapsed >= m_dutyPeriod) {
    // rolled into a new duty-cycle period (Assumption 2): redraw the prior belief to the true
    // D_TRUE[c] (_ensure_period_state's d0_fn(c) for oracle info), forget the previous
    // period's "confirmed on" status. Advance periodStart by exactly the number of whole
    // periods elapsed -- NOT to `now` -- so it stays phase-locked to this name's original
    // first-touch boundary. Setting it to `now` would make an idle name's belief re-draw a
    // fresh, optimistic prior on *every* touch after any gap, regardless of how many real
    // periods actually passed while it sat idle (world.PERIOD_ON's periods are fixed-length and
    // phase-locked from world creation in pacer/world.py; nothing here should drift relative to
    // that once a name's phase is established).
    auto periods = elapsed / m_dutyPeriod; // integer number of whole periods elapsed
    state.periodStart += periods * m_dutyPeriod;
    state.belief = oracleInfo(name).dutyCycle;
    state.confirmedUntil = time::steady_clock::TimePoint::min();
  }
}

double
MaclarnStrategy::remainingFreshness(const NameState& state, time::steady_clock::TimePoint now) const
{
  // forward_step_core's `value`/`remaining` (Eqs. 7-8) are slot *counts* (0..T_D), not seconds --
  // `residual()`/`cfg.T_D - (t - episode_start[c])` are computed against the slot index t. Divide
  // by the slot interval so this returns the same units: a lambda calibrated against
  // pacer/engine.py's slot-scaled gain (e.g. calibrate_lambda()'s output) only threshold-matches
  // if the gain's magnitude here is on the same scale, not off by periodSeconds/slotSeconds.
  double periodSlots = toSeconds(m_dutyPeriod) / toSeconds(m_slotInterval);
  double elapsedSlots = toSeconds(time::duration_cast<time::nanoseconds>(now - state.periodStart))
                         / toSeconds(m_slotInterval);
  return std::max(0.0, periodSlots - elapsedSlots);
}

void
MaclarnStrategy::afterReceiveInterest(const Interest& interest, const FaceEndpoint& ingress,
                                      const shared_ptr<pit::Entry>& pitEntry)
{
  if (hasPendingOutRecords(*pitEntry)) {
    // Aggregated onto an already-pending fetch: this is the PIT-aggregation case (Python's
    // waiting[c] += n_arr); NFD's forwarder already did the aggregation, nothing to do here.
    // The fetch will be settled by the outstanding probe's success/timeout.
    return;
  }

  const fib::Entry& fibEntry = this->lookupFib(*pitEntry);
  const fib::NextHopList& nexthops = fibEntry.getNextHops();
  auto it = std::find_if(nexthops.begin(), nexthops.end(), [&] (const auto& nexthop) {
    return isNextHopEligible(ingress.face, interest, nexthop, pitEntry);
  });

  if (it == nexthops.end()) {
    NFD_LOG_DEBUG(interest << " from=" << ingress << " noNextHop");
    lp::NackHeader nackHeader;
    nackHeader.setReason(lp::NackReason::NO_ROUTE);
    this->sendNack(nackHeader, ingress.face, pitEntry);
    this->rejectPendingInterest(pitEntry);
    return;
  }

  auto now = time::steady_clock::now();
  const Name& name = interest.getName();
  NameState& state = getOrCreateState(name);
  refreshPeriod(name, state, now);

  OracleInfo info = oracleInfo(name);
  // "confirmed" (a success already this duty-cycle period) only pins belief at 1.0 (Assumption
  // 3) -- forward_step_core has no separate bypass of the gain check or the probe-budget token
  // for it. A confirmed producer's requests still compete for PROBE_BUDGET like everything else
  // in the same slot's `order` (they just tend to win, since belief=1.0 makes for a strong
  // gain). Previously this branch gave confirmed requests infinite gain *and* skipped the token
  // bucket entirely -- free, unthrottled forwarding for the rest of the period once any single
  // success happened, which silently violated the single-radio energy budget (Eq. 7) and
  // measurably inflated SAT/HR wherever cache churn was low enough for "confirmed" to matter
  // (see docs/VALIDATION.md).
  double remaining = remainingFreshness(state, now);
  // forward_step_core: gain = rho_c * belief * n_i * value - lam * e_bar. FRESH
  // (use_rho_weight=False) forces rho_c to 1; e_bar reduces to m_probeCost exactly at
  // E_FAIL_RATIO=1.0 (see m_probeCost's comment -- the failure-premium pricing isn't
  // implemented beyond that default here).
  double rho_c = m_demandWeighted ? info.rho : 1.0;
  double gain = rho_c * state.belief * info.linkQuality * remaining - m_lambda * m_probeCost;

  if (gain < 0) {
    // Eq. 8: negative marginal gain -> abandon, matching Python's "abandon: unserved"
    NFD_LOG_DEBUG(interest << " from=" << ingress << " gain=" << gain << " abandon");
    this->rejectPendingInterest(pitEntry);
    return;
  }

  if (m_tokens == 0) {
    // Single-radio energy budget for this slot is exhausted (Eq. 7): do nothing now.
    // The consumer's own Interest-lifetime retransmission plays the role of the next
    // round in the Python model's per-slot loop.
    NFD_LOG_DEBUG(interest << " from=" << ingress << " no-energy-budget");
    return;
  }
  --m_tokens;
  // Still used below to decide whether to track this send for belief-decay-on-timeout: a
  // confirmed producer's failed re-fetch is pure channel loss under Assumption 3 (D-uncertainty
  // is already resolved this period), so it must not decay belief the way an unconfirmed probe's
  // timeout does -- see onProbeTimeout(). Not gating the token/gain check above anymore (that was
  // the bug); only this narrower belief-decay distinction remains confirmed-specific, matching
  // forward_step_core's own success branch: "else: confirmed and failed -- pure channel loss;
  // belief stays 1.0".
  bool confirmed = now < state.confirmedUntil;

  Face& outFace = it->getFace();
  this->sendInterest(interest, outFace, pitEntry);
  NFD_LOG_DEBUG(interest << " from=" << ingress << " forward-to=" << outFace.getId()
                << " belief=" << state.belief << " gain=" << gain);

  if (!confirmed) {
    auto lifetime = time::duration_cast<time::nanoseconds>(
      pitEntry->getInterest().getInterestLifetime());
    state.timeoutEvent = getScheduler().schedule(lifetime, [this, name] { onProbeTimeout(name); });
    afterProbeSent(name);
  }
}

void
MaclarnStrategy::beforeSatisfyInterest(const Data& data, const FaceEndpoint& ingress,
                                       const shared_ptr<pit::Entry>& pitEntry)
{
  auto it = m_state.find(pitEntry->getName());
  if (it == m_state.end()) {
    return;
  }

  NameState& state = it->second;
  bool wasPending = static_cast<bool>(state.timeoutEvent); // only outstanding probes count as
                                                            // "answered"
  state.timeoutEvent.cancel();
  // Success (forward_step_core): belief -> 1.0, not back to the prior -- Assumption 3 says the
  // producer is now certain to be on for the rest of this period, and every further request
  // this period skips probing/threshold entirely (confirmedUntil).
  state.belief = 1.0;
  state.confirmedUntil = time::steady_clock::now() + m_dutyPeriod;
  if (wasPending) {
    afterProbeOutcome(pitEntry->getName(), true);
  }
}

void
MaclarnStrategy::onProbeTimeout(const Name& name)
{
  auto it = m_state.find(name);
  if (it == m_state.end()) {
    return;
  }

  NameState& state = it->second;
  // Eq. 2 / estimators.py::belief_update Bayesian belief-decay update on probe failure
  double d = state.belief;
  double ni = oracleInfo(name).linkQuality;
  double denom = d * (1 - ni) + (1 - d);
  state.belief = denom > 0 ? d * (1 - ni) / denom : d; // guards the degenerate d=1,n=1 case,
                                                        // matching belief_update()'s own guard
  NFD_LOG_DEBUG(name << " probe-timeout belief->" << state.belief);
  afterProbeOutcome(name, false);
}

void
MaclarnStrategy::replenishTokens()
{
  m_tokens = m_probeBudget;
  getScheduler().schedule(m_slotInterval, [this] { replenishTokens(); });
}

} // namespace fw
} // namespace nfd
