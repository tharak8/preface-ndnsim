/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/*
 * PrefaceStrategy - see preface-strategy.hpp for the model this implements, and
 * docs/CORRECTNESS.md for the semantics that are easy to get wrong when changing it.
 */

#include "preface-strategy.hpp"
#include "algorithm.hpp"
#include "common/global.hpp"
#include "common/logger.hpp"

#include <ndn-cxx/util/random.hpp>

#include <algorithm>
#include <cmath>
#include <vector>

namespace nfd {
namespace fw {

NFD_LOG_INIT(PrefaceStrategy);
NFD_REGISTER_STRATEGY(PrefaceStrategy);

static double
toSeconds(time::nanoseconds d)
{
  return static_cast<double>(d.count()) / 1e9;
}

/** \brief floor division, so a period index stays correct for times before the phase anchor */
static int64_t
floorDiv(int64_t a, int64_t b)
{
  int64_t q = a / b;
  if ((a % b != 0) && ((a < 0) != (b < 0))) {
    --q;
  }
  return q;
}

static time::nanoseconds
nowNs()
{
  // ndnSIM binds ndn-cxx's steady_clock straight to Simulator::Now() (see
  // utils/ndn-time.cpp), so this is absolute simulation time -- which is what the
  // duty-cycle phase in OracleInfo is expressed against.
  return time::duration_cast<time::nanoseconds>(time::steady_clock::now().time_since_epoch());
}

std::map<Name, PrefaceStrategy::OracleInfo>&
PrefaceStrategy::getOracleInfoMap()
{
  static std::map<Name, OracleInfo> info;
  return info;
}

void
PrefaceStrategy::SetOracleInfo(const Name& prefix, double dutyCycle, double linkQuality,
                               double rho, time::nanoseconds periodPhase)
{
  getOracleInfoMap()[prefix] = OracleInfo{dutyCycle, linkQuality, rho, periodPhase};
}

void
PrefaceStrategy::ClearOracleInfo()
{
  getOracleInfoMap().clear();
}

PrefaceStrategy::PrefaceStrategy(Forwarder& forwarder, const Name& name)
  : Strategy(forwarder)
{
  ParsedInstanceName parsed = parseInstanceName(name);
  if (!parsed.parameters.empty()) {
    processParams(parsed.parameters);
  }

  if (parsed.version && *parsed.version != getStrategyName()[-1].toVersion()) {
    NDN_THROW(std::invalid_argument(
      "PrefaceStrategy does not support version " + to_string(*parsed.version)));
  }
  this->setInstanceName(makeInstanceName(name, getStrategyName()));

  if (!m_slotOffsetExplicit) {
    m_slotOffset = m_slotInterval * 2 / 5;
  }
  m_fallbackInfo = OracleInfo{m_initialBelief, m_linkEstimate,
                              toSeconds(m_slotInterval) / toSeconds(m_dutyPeriod),
                              time::nanoseconds::zero()};

  // First tick at the first slot boundary + offset. Everything the strategy does happens in
  // runSlot(); afterReceiveInterest() only opens/joins episodes.
  m_slotEvent = getScheduler().schedule(m_slotOffset, [this] { runSlot(); });

  NFD_LOG_DEBUG("probe-budget=" << m_probeBudget << " probe-cost=" << m_probeCost
                << " lambda=" << m_lambda << " slot-duration=" << m_slotInterval
                << " period=" << m_dutyPeriod << " slot-offset=" << m_slotOffset
                << " demand-weighted=" << m_demandWeighted);
}

const Name&
PrefaceStrategy::getStrategyName()
{
  static const auto strategyName = Name("/localhost/nfd/strategy/preface").appendVersion(1);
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
PrefaceStrategy::processParams(const PartialName& parsed)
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
      else if (f == "slot-offset") {
        m_slotOffset = time::milliseconds(boost::lexical_cast<int64_t>(s));
        m_slotOffsetExplicit = true;
      }
      else if (f == "demand-weighted") {
        m_demandWeighted = boost::lexical_cast<bool>(s);
      }
      else if (f == "clock") {
        if (s == "publication") {
          m_publicationClock = true;
        }
        else if (s == "episode") {
          m_publicationClock = false;
        }
        else {
          NDN_THROW(std::invalid_argument("clock must be publication or episode, got: " + s));
        }
      }
      else if (f == "estimated") {
        m_estimated = boost::lexical_cast<bool>(s);
      }
      else if (f == "belief-floor") {
        m_beliefFloor = boost::lexical_cast<double>(s);
      }
      else if (f == "explore") {
        m_explore = boost::lexical_cast<double>(s);
      }
      else if (f == "coverage") {
        m_coverage = boost::lexical_cast<double>(s);
      }
      else if (f == "dual-step") {
        m_dualStep = boost::lexical_cast<double>(s);
      }
      else if (f == "dual-target") {
        m_dualTarget = boost::lexical_cast<double>(s);
      }
      else if (f == "policy") {
        if (s == "preface") {
          m_policy = Policy::PreFACE;
        }
        else if (s == "la") {
          m_policy = Policy::LA;
        }
        else {
          NDN_THROW(std::invalid_argument("policy must be preface or la, got: " + s));
        }
      }
      else {
        NDN_THROW(std::invalid_argument(
          "Parameter should be one of probe-budget, probe-cost, lambda, link-estimate, "
          "initial-belief, slot-duration, period, slot-offset, demand-weighted, clock, policy"));
      }
    }
    catch (const boost::bad_lexical_cast&) {
      NDN_THROW(std::invalid_argument("Invalid value for " + f + ": " + s));
    }
  }
  if (!periodExplicit) {
    // No "period~" given: T_D = 1 slot, i.e. the duty-cycle/freshness period is the slot
    // interval -- matches every scenario written before this field existed.
    m_dutyPeriod = m_slotInterval;
  }
}

const PrefaceStrategy::OracleInfo&
PrefaceStrategy::oracleInfo(const Name& name) const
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
  // defaults (m_fallbackInfo, filled in by the constructor). The oracle path has no
  // equivalent -- world.RHO/D_TRUE/N_LINK are always fully populated -- but a forwarder that
  // isn't told the world's parameters has to assume something. rho is "one request per
  // duty-cycle period", expressed per *slot* to match the units SetOracleInfo() documents.
  return m_fallbackInfo;
}

PrefaceStrategy::NameState&
PrefaceStrategy::getOrCreateState(const Name& name)
{
  auto it = m_state.find(name);
  if (it != m_state.end()) {
    return it->second;
  }

  NameState state;
  state.info = &oracleInfo(name);   // stable: entries live in a static std::map
  state.belief = state.info->dutyCycle;
  auto result = m_state.emplace(name, std::move(state));
  return result.first->second;
}

void
PrefaceStrategy::refreshPeriod(NameState& state, time::nanoseconds now)
{
  // Which duty-cycle period is the producer in right now? Boundaries sit at
  // phase + k * T_D, matching the producer's own toggle schedule (DutyCycleProducer's
  // PhaseOffset) and this strategy's own period index.
  int64_t k = floorDiv((now - state.info->phase).count(), m_dutyPeriod.count());
  if (k == state.periodIndex) {
    return;
  }
  // Rolled into a new period (Assumption 2): the producer has redrawn its on/off state, so
  // the belief goes back to the true prior D_TRUE[c] and last period's "confirmed on" is
  // forgotten: on a rollover the belief returns to the producer's true duty cycle.
  if (state.periodIndex != std::numeric_limits<int64_t>::min()) {
    closePeriod(state);            // fold the closing period into d_hat before resetting
  }
  state.periodIndex = k;
  state.belief = m_estimated ? estDuty(state) : state.info->dutyCycle;
  state.confirmed = false;
}

double
PrefaceStrategy::remainingSlots(const NameState& state, time::nanoseconds now) const
{
  double periodSlots = toSeconds(m_dutyPeriod) / toSeconds(m_slotInterval);
  double ageSlots = toSeconds(now - state.clockStart) / toSeconds(m_slotInterval);
  return periodSlots - ageSlots;
}

double
PrefaceStrategy::estLink(const NameState& state) const
{
  if (!m_estimated) {
    return state.info->linkQuality;
  }
  if (state.linkEm >= 0.0) {
    return state.linkEm;            // joint EM over the period records and the clean trials
  }
  if (state.nTrials == 0) {
    return m_linkEstimate;          // nothing observed yet
  }
  // Eq. (7). Clamped away from 0 and 1: q = 1-(1-n)^M in estDuty() divides by this, and a
  // run of failures early on would otherwise make n_hat = 0 and the duty estimate undefined.
  double v = static_cast<double>(state.nSuccesses) / static_cast<double>(state.nTrials);
  return std::min(0.999, std::max(0.001, v));
}

double
PrefaceStrategy::estDuty(const NameState& state) const
{
  if (!m_estimated) {
    return state.info->dutyCycle;
  }
  if (state.dPeriods == 0) {
    return std::max(m_beliefFloor, m_initialBelief);
  }
  // Eq. (dhat): E[Z_r] = d q_r with q_r = 1 - (1-n)^{M_r}, M_r the probes of period r, so
  // d_hat = sum_r Z_r / sum_r q_r. M_r is the policy's own choice and changes from period to
  // period, so the q_r are summed per period rather than taken at the mean M (which Jensen's
  // inequality biases). A threshold that keeps M at 1 keeps every q_r small and the estimate
  // noisy -- Remark 9's feedback loop, which m_beliefFloor and m_explore exist to break.
  double miss = 1.0 - estLink(state);
  double qSum = 0.0;
  for (size_t m = 1; m < state.dPeriodsByM.size(); ++m) {
    qSum += static_cast<double>(state.dPeriodsByM[m]) * (1.0 - std::pow(miss, static_cast<double>(m)));
  }
  if (qSum <= 1e-9) {
    return std::max(m_beliefFloor, m_initialBelief);
  }
  return std::min(1.0, std::max(m_beliefFloor, static_cast<double>(state.dAnswered) / qSum));
}

double
PrefaceStrategy::estRho(const NameState& state) const
{
  if (!m_estimated) {
    return state.info->rho;
  }
  if (m_slotsElapsed == 0) {
    return state.info->rho;
  }
  // Every Interest, aggregated ones included. Counting PIT insertions instead measures
  // 1-(1-gamma p_c)^C, which is smaller by exactly the aggregation factor m_c.
  return static_cast<double>(state.arrivals) / static_cast<double>(m_slotsElapsed);
}

void
PrefaceStrategy::closePeriod(NameState& state)
{
  if (state.probesThisPeriod == 0) {
    return;                          // a period with no probe carries no information about d
  }
  ++state.dPeriods;
  state.dProbeTotal += state.probesThisPeriod;
  if (state.dPeriodsByM.size() <= state.probesThisPeriod) {
    state.dPeriodsByM.resize(state.probesThisPeriod + 1, 0);
  }
  ++state.dPeriodsByM[state.probesThisPeriod];
  if (state.answeredThisPeriod) {
    ++state.dAnswered;
  }
  if (m_estimated) {
    if (state.answeredThisPeriod && state.firstAnswerK > 0) {
      ++state.emAnswered;
      state.emAnswerKSum += state.firstAnswerK;
    }
    else if (!state.answeredThisPeriod) {
      if (state.emUnansweredByJ.size() <= state.probesThisPeriod) {
        state.emUnansweredByJ.resize(state.probesThisPeriod + 1, 0);
      }
      ++state.emUnansweredByJ[state.probesThisPeriod];
    }
    updateLinkEm(state);
  }
  state.probesThisPeriod = 0;
  state.answeredThisPeriod = false;
  state.firstAnswerK = 0;
}

void
PrefaceStrategy::updateLinkEm(NameState& state) const
{
  // Likelihood per period: answered at probe k -> w (1-n)^{k-1} n; unanswered after j probes
  // -> (1-w) + w (1-n)^j. Clean post-confirmation trials add n^s (1-n)^{t-s}. EM treats the
  // duty state of an unanswered period as missing: its posterior of being awake is
  // p_j = w(1-n)^j / ((1-w) + w(1-n)^j). The policy's stopping depends only on what it
  // observed, so it does not enter the likelihood.
  uint64_t unanswered = 0;
  for (auto u : state.emUnansweredByJ) {
    unanswered += u;
  }
  if (state.emAnswered == 0 && state.nTrials == 0) {
    return;                          // no success seen yet: n is not identified
  }
  double w = 0.5;
  double n = state.linkEm >= 0.0 ? state.linkEm : 0.5;
  for (int it = 0; it < 200; ++it) {
    double awakeU = 0.0, awakeProbesU = 0.0;
    for (size_t j = 1; j < state.emUnansweredByJ.size(); ++j) {
      if (state.emUnansweredByJ[j] == 0) {
        continue;
      }
      double a = w * std::pow(1.0 - n, static_cast<double>(j));
      double p = a / ((1.0 - w) + a);
      awakeU += p * state.emUnansweredByJ[j];
      awakeProbesU += p * state.emUnansweredByJ[j] * static_cast<double>(j);
    }
    double periods = static_cast<double>(state.emAnswered + unanswered);
    double wNew = periods > 0 ? (state.emAnswered + awakeU) / periods : w;
    double trials = static_cast<double>(state.emAnswerKSum) + awakeProbesU + state.nTrials;
    double nNew = trials > 0 ? (state.emAnswered + state.nSuccesses) / trials : n;
    wNew = std::min(0.999, std::max(0.001, wNew));
    nNew = std::min(0.999, std::max(0.001, nNew));
    bool done = std::abs(wNew - w) < 1e-7 && std::abs(nNew - n) < 1e-7;
    w = wNew;
    n = nNew;
    if (done) {
      break;
    }
  }
  state.linkEm = n;
}

void
PrefaceStrategy::updatePrice(size_t probesThisSlot)
{
  if (m_dualStep <= 0.0) {
    return;                          // fixed-price mode: every oracle sweep runs here
  }
  // lambda <- [lambda + eta (E - B)]^+, the projected dual descent of Section IV-C, stepped
  // once per slot on the realized energy of that slot.
  double realized = static_cast<double>(probesThisSlot) * m_probeCost;
  m_lambda = std::max(0.0, m_lambda + m_dualStep * (realized - m_dualTarget));
}

void
PrefaceStrategy::afterReceiveInterest(const Interest& interest, const FaceEndpoint& ingress,
                                      const shared_ptr<pit::Entry>& pitEntry)
{
  auto now = nowNs();
  const Name& name = interest.getName();
  NameState& state = getOrCreateState(name);
  refreshPeriod(state, now);

  afterRequestArrived(name);

  if (!state.episodeActive) {
    // An arrival opens an episode when nothing is cached (a CS hit never reaches a strategy) and no
    // episode pending, so this request opens one.
    state.episodeActive = true;
    state.episodeStart = now;
    // refreshPeriod() above has set periodIndex to the producer's current period, whose
    // boundary is the publication the residual freshness is counted from (Eq. rtof).
    state.clockStart = m_publicationClock
      ? state.info->phase + state.periodIndex * m_dutyPeriod
      : now;
    state.waiting = 0;
    state.probeOutstanding = false;
  }
  // One more request waiting behind this episode. NFD has already PIT-aggregated it onto
  // the episode's entry; all we add is the count, which is what a success will credit as
  // served.
  ++state.waiting;
  ++state.arrivals;                  // rho_hat counts every request, not every PIT insertion
  state.pitEntry = pitEntry;

  // Hold the PIT entry open for the rest of the episode. Without this NFD would finalize it
  // one Interest lifetime from the last arrival, which is far shorter than the T_D window the
  // model gives an episode -- and the strategy, not NFD, is what ends an episode here (on
  // fetch, give-up, or expiry).
  auto remaining = state.clockStart + m_dutyPeriod - now;
  if (remaining <= time::nanoseconds::zero()) {
    endEpisode(name, state, EpisodeEnd::EXPIRED, now);
    return;
  }
  this->setExpiryTimer(pitEntry, time::duration_cast<time::milliseconds>(remaining));

  // No forwarding here on purpose: runSlot() ranks the whole slot's pending episodes by gain
  // before spending the probe budget (Eq. 10). See the header comment.
  NFD_LOG_TRACE(name << " from=" << ingress << " waiting=" << state.waiting);
}

void
PrefaceStrategy::afterContentStoreHit(const Data& data, const FaceEndpoint& ingress,
                                      const shared_ptr<pit::Entry>& pitEntry)
{
  if (m_estimated) {
    ++getOrCreateState(pitEntry->getName()).arrivals;   // rho_hat counts every request
  }
  Strategy::afterContentStoreHit(data, ingress, pitEntry);
}

void
PrefaceStrategy::beforeSatisfyInterest(const Data& data, const FaceEndpoint& ingress,
                                       const shared_ptr<pit::Entry>& pitEntry)
{
  auto it = m_state.find(pitEntry->getName());
  if (it == m_state.end()) {
    return;
  }
  NameState& state = it->second;
  if (!state.episodeActive) {
    return;
  }

  auto now = nowNs();
  // Success branch: belief -> 1.0 and the producer counts as confirmed
  // for the rest of *this* duty-cycle period (Assumption 3). Note this is a strong, not
  // infinite, gain -- a confirmed producer's requests still compete for PROBE_BUDGET.
  if (state.probeOutstanding && state.probePostConfirmed) {
    ++state.nTrials; ++state.nSuccesses;   // clean Bernoulli(n_i) trial, eq. (7)
  }
  if (state.probeOutstanding && !state.answeredThisPeriod) {
    state.firstAnswerK = state.probesThisPeriod;   // this period's answering probe (EM record)
  }
  state.answeredThisPeriod = true;
  state.belief = 1.0;
  state.confirmed = true;
  if (state.probeOutstanding) {
    state.probeOutstanding = false;
    afterProbeOutcome(pitEntry->getName(), true);
  }
  endEpisode(pitEntry->getName(), state, EpisodeEnd::FETCHED, now);
}

void
PrefaceStrategy::endEpisode(const Name& name, NameState& state, EpisodeEnd why,
                            time::nanoseconds now)
{
  if (!state.episodeActive) {
    return;
  }
  double ageSlots = toSeconds(now - state.episodeStart) / toSeconds(m_slotInterval);
  double freshAgeSlots = toSeconds(now - state.clockStart) / toSeconds(m_slotInterval);
  uint64_t waiting = state.waiting;

  state.episodeActive = false;
  state.waiting = 0;
  state.probeOutstanding = false;
  auto pe = state.pitEntry.lock();
  state.pitEntry.reset();

  if (why != EpisodeEnd::FETCHED && pe != nullptr) {
    // The requests behind an abandoned or expired episode are
    // simply never served. Dropping the PIT entry is how that reads in NFD.
    this->rejectPendingInterest(pe);
  }

  afterEpisodeEnded(name, waiting, why, ageSlots, freshAgeSlots);
}

bool
PrefaceStrategy::sendProbe(const Name& name, NameState& state)
{
  auto pe = state.pitEntry.lock();
  if (pe == nullptr) {
    return false;
  }

  const fib::Entry& fibEntry = this->lookupFib(*pe);
  const fib::NextHopList& nexthops = fibEntry.getNextHops();
  // Any nexthop that isn't itself a requester. (The star topology has no local-scope names,
  // so there is no scope check to make here.)
  auto it = std::find_if(nexthops.begin(), nexthops.end(), [&] (const auto& nexthop) {
    return pe->getInRecord(nexthop.getFace()) == pe->in_end();
  });
  if (it == nexthops.end()) {
    return false;
  }

  // A fresh Nonce per probe. Without it the producer's own forwarder sees the second and
  // every later probe of an episode as a duplicate Nonce, answers Nack~DUPLICATE and never
  // hands the Interest to the app -- so an episode could only ever be probed once.
  Interest probe(pe->getInterest());
  probe.refreshNonce();
  // One slot, not the consumer's full T_D lifetime: the probe must leave no PIT entry behind
  // at the producer, or the producer's best-route strategy suppresses next slot's probe as a
  // retransmission.
  probe.setInterestLifetime(time::duration_cast<time::milliseconds>(m_slotInterval));

  this->sendInterest(probe, it->getFace(), pe);
  return true;
}

/** Attempts LA allows a pending episode per duty-cycle period. At the published value of 1,
 *  a failed attempt abandons the episode immediately. */
static constexpr int LA_MAX_ATTEMPTS = 1;

void
PrefaceStrategy::runSlotLa(time::nanoseconds now)
{
  // LA as published, under the one radio every policy shares. No marginal-gain threshold,
  // no demand weighting and no belief: every pending episode that has attempts left this
  // period is eligible for one probe, and the slot's probe budget (one transmission per
  // minislot in the system model) is spent on the oldest of them first, as
  // engine.py::forward_step_la(budgeted=True) does. An eligible episode the budget does not
  // reach stays pending without a strike. Expiry and the per-period strike
  // counter are the only things that end an episode other than a successful fetch.
  std::vector<const Name*> ending;    // expiry: the T_D window ran out
  std::vector<const Name*> exhausted; // gave up: no attempts left for this content this period
  std::vector<std::pair<const Name*, NameState*>> attempts;

  for (auto& kv : m_state) {
    NameState& state = kv.second;
    if (!state.episodeActive || state.probeOutstanding) {
      continue;
    }
    refreshPeriod(state, now);

    if (state.pitEntry.expired() || remainingSlots(state, now) <= 0) {
      ending.push_back(&kv.first);
      continue;
    }
    // strikes are per duty-cycle period, so a new period restores the episode's attempt
    if (state.laStrikesPeriod != state.periodIndex) {
      state.laStrikes = 0;
      state.laStrikesPeriod = state.periodIndex;
    }
    if (state.laStrikes >= LA_MAX_ATTEMPTS) {
      // Out of attempts for this content this period. The rule *deletes* the episode
      // here ("episodes_gave_up += 1; _delete_episode(c)") rather than letting it wait for
      // the next period -- strikes are per content, not per episode, so a second episode
      // opened for the same content inside one period inherits the spent attempt and dies
      // immediately. Leaving it pending instead was measurably wrong: LA's mean delay went to
      // 11.09 slots against the correct 0.00, and SAT to 0.599 against 0.35, because
      // those lingering episodes went on to be fetched later.
      exhausted.push_back(&kv.first);
      continue;
    }
    attempts.emplace_back(&kv.first, &state);
  }

  for (const Name* name : ending) {
    endEpisode(*name, m_state[*name], EpisodeEnd::EXPIRED, now);
  }
  for (const Name* name : exhausted) {
    endEpisode(*name, m_state[*name], EpisodeEnd::GAVE_UP, now);
  }

  std::stable_sort(attempts.begin(), attempts.end(), [] (const auto& a, const auto& b) {
    return a.second->episodeStart < b.second->episodeStart;
  });
  if (attempts.size() > m_probeBudget) {
    attempts.resize(m_probeBudget);
  }
  for (const auto& a : attempts) {
    if (!sendProbe(*a.first, *a.second)) {
      endEpisode(*a.first, *a.second, EpisodeEnd::EXPIRED, now);
      continue;
    }
    a.second->probeOutstanding = true;
    afterProbeSent(*a.first);
  }
}

void
PrefaceStrategy::runSlot()
{
  m_slotEvent = getScheduler().schedule(m_slotInterval, [this] { runSlot(); });

  auto now = nowNs();
  double periodSlots = toSeconds(m_dutyPeriod) / toSeconds(m_slotInterval);

  // ---- 1. Resolve last slot's probes -------------------------------------------------
  // A probe that was not answered within its slot failed. The model resolves the outcome
  // inline (`success = producer_on and rng < N_LINK`); here the answer arrives as Data
  // inside the slot (beforeSatisfyInterest) or not at all.
  std::vector<const Name*> laFailed;
  for (auto& kv : m_state) {
    NameState& state = kv.second;
    if (!state.probeOutstanding) {
      continue;
    }
    state.probeOutstanding = false;
    if (state.probePostConfirmed) {
      ++state.nTrials;                     // answered-or-not, this is a link trial
    }
    if (m_policy == Policy::LA) {
      // A failed attempt is a strike, and the attempt limit is 1, so the
      // episode is abandoned outright. LA keeps no belief, so there is nothing to update.
      ++state.laStrikes;
      afterProbeOutcome(kv.first, false);
      if (state.laStrikes >= LA_MAX_ATTEMPTS && state.episodeActive) {
        laFailed.push_back(&kv.first);
      }
      continue;
    }
    if (!state.confirmed) {
      // Eq. 2 / estimators.py::belief_update -- Bayesian decay on a failed probe. A
      // *confirmed* producer's failed re-fetch is pure channel loss (Assumption 3 already
      // resolved the d-uncertainty this period), so belief stays 1.0.
      double d = state.belief;
      double ni = estLink(state);
      double denom = d * (1 - ni) + (1 - d);
      state.belief = denom > 0 ? d * (1 - ni) / denom : d;
    }
    afterProbeOutcome(kv.first, false);
  }
  for (const Name* name : laFailed) {
    endEpisode(*name, m_state[*name], EpisodeEnd::GAVE_UP, now);
  }

  if (m_policy == Policy::LA) {
    runSlotLa(now);
    return;
  }

  // ---- 2. Rank every pending episode by marginal gain (Eqs. 7-8, 10) -----------------
  std::vector<std::tuple<double, const Name*, NameState*>> ranked;
  std::vector<const Name*> expired;
  ranked.reserve(m_state.size());

  for (auto& kv : m_state) {
    NameState& state = kv.second;
    if (!state.episodeActive) {
      continue;
    }
    refreshPeriod(state, now);

    if (state.pitEntry.expired()) {
      // NFD finalized the entry out from under us (e.g. every in-record expired); the
      // episode has nothing left to satisfy.
      expired.push_back(&kv.first);
      continue;
    }

    double remaining = remainingSlots(state, now);
    if (remaining <= 0) {
      expired.push_back(&kv.first);
      continue;
    }
    if (m_beliefFloor > 0.0 && state.belief < m_beliefFloor) {
      // Remark 9's first remedy. Without it an early underestimate is self-confirming: it
      // tightens the threshold, which cuts M, which degrades the next estimate.
      state.belief = m_beliefFloor;
    }

    // gain = rho_c * belief * n_i * value - lam * e_bar.
    // FRESH (use_rho_weight=False) forces rho_c to 1. e_bar reduces to m_probeCost exactly
    // when a failed probe costs the same as a successful one. `remaining` is in slots,
    // and rho is per slot,
    // so the whole expression is in the same units the paper's lambda was calibrated in.
    double rho = m_demandWeighted ? estRho(state) : 1.0;
    // Remark 9's third remedy, priced into the index rather than pre-empting it: a producer
    // whose duty-cycle estimate rests on few observed periods is worth probing for the
    // information alone, and that worth is expressed in the same units the price is. It
    // decays as the estimate fills in, and it is zero when m_coverage is.
    double coverage = m_coverage > 0.0
      ? m_coverage * m_lambda * m_probeCost / (1.0 + static_cast<double>(state.dPeriods))
      : 0.0;
    double gain = rho * state.belief * estLink(state) * remaining
                  + coverage - m_lambda * m_probeCost;
    ranked.emplace_back(gain, &kv.first, &state);
  }

  for (const Name* name : expired) {
    endEpisode(*name, m_state[*name], EpisodeEnd::EXPIRED, now);
  }

  std::sort(ranked.begin(), ranked.end(),
            [] (const auto& a, const auto& b) { return std::get<0>(a) > std::get<0>(b); });

  // ---- 3. Abandon negative gain, then spend the slot's probe budget in rank order ----
  size_t probed = 0;
  for (const auto& entry : ranked) {
    double gain = std::get<0>(entry);
    const Name& name = *std::get<1>(entry);
    NameState& state = *std::get<2>(entry);

    if (gain < 0) {
      // Remark 9's second remedy, applied before the give-up rather than after it: with
      // probability m_explore, spend a probe the threshold would have withheld. This is what
      // keeps periods with M >= 2 occurring, and with them the separability of (d, n). The
      // probe is charged like any other, so its cost appears in realized energy.
      bool explore = m_explore > 0.0 && probed < m_probeBudget
                     && m_uniform(ndn::random::getRandomNumberEngine()) < m_explore;
      if (!explore) {
        // Eq. 8: negative marginal gain -> abandon, and the waiting requests go unserved.
        NFD_LOG_DEBUG(name << " gain=" << gain << " abandon");
        endEpisode(name, state, EpisodeEnd::GAVE_UP, now);
        continue;
      }
      NFD_LOG_DEBUG(name << " gain=" << gain << " explore");
    }
    if (probed >= m_probeBudget) {
      // Eq. 7: the single radio's budget for this slot is spent. The episode stays pending
      // and is re-ranked next slot -- deferral, not a give-up.
      continue;
    }
    if (!sendProbe(name, state)) {
      endEpisode(name, state, EpisodeEnd::EXPIRED, now);
      continue;
    }
    ++probed;
    state.probeOutstanding = true;
    state.probePostConfirmed = state.confirmed;
    ++state.probesThisPeriod;
    afterProbeSent(name);
    NFD_LOG_DEBUG(name << " probe gain=" << gain << " belief=" << state.belief
                  << " remaining=" << remainingSlots(state, now) << "/" << periodSlots);
  }

  ++m_slotsElapsed;
  updatePrice(probed);
}

} // namespace fw
} // namespace nfd
