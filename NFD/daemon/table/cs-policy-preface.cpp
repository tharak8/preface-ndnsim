/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/*
 * PrefaceLuPolicy - see cs-policy-preface.hpp for the model this implements.
 */

#include "cs-policy-preface.hpp"
#include "cs.hpp"

#include <algorithm>

namespace nfd {
namespace cs {
namespace preface {

const std::string PrefaceLuPolicy::POLICY_NAME = "preface-lu";
NFD_REGISTER_CS_POLICY(PrefaceLuPolicy);

const double PrefaceLuPolicy::POPULARITY_EWMA_ALPHA = 0.3;
const double PrefaceLuPolicy::POPULARITY_PRIOR = 1.0;

static double
toSeconds(time::nanoseconds d)
{
  return static_cast<double>(d.count()) / 1e9;
}

PrefaceLuPolicy::PrefaceLuPolicy()
  : Policy(POLICY_NAME)
{
}

std::map<Name, double>&
PrefaceLuPolicy::getLinkWeights()
{
  static std::map<Name, double> weights;
  return weights;
}

void
PrefaceLuPolicy::SetLinkWeight(const Name& prefix, double weight)
{
  getLinkWeights()[prefix] = weight;
}

void
PrefaceLuPolicy::ClearLinkWeights()
{
  getLinkWeights().clear();
}

double
PrefaceLuPolicy::linkWeight(const Name& name)
{
  double best = 1.0;
  size_t bestLen = 0;
  bool found = false;
  for (const auto& kv : getLinkWeights()) {
    if (kv.first.isPrefixOf(name) && (!found || kv.first.size() >= bestLen)) {
      best = kv.second;
      bestLen = kv.first.size();
      found = true;
    }
  }
  return best;
}

std::map<Name, double>&
PrefaceLuPolicy::getDutyCycles()
{
  static std::map<Name, double> d;
  return d;
}

double&
PrefaceLuPolicy::periodSeconds()
{
  static double v = 0.0;
  return v;
}

double&
PrefaceLuPolicy::capSeconds()
{
  static double v = 0.0;
  return v;
}

void
PrefaceLuPolicy::SetDutyCycle(const Name& prefix, double d)
{
  getDutyCycles()[prefix] = d;
}

void
PrefaceLuPolicy::SetPeriods(double period, double cap)
{
  periodSeconds() = period;
  capSeconds() = cap;
}

double
PrefaceLuPolicy::dutyCycle(const Name& name)
{
  double best = 1.0;
  size_t bestLen = 0;
  bool found = false;
  for (const auto& kv : getDutyCycles()) {
    if (kv.first.isPrefixOf(name) && (!found || kv.first.size() >= bestLen)) {
      best = kv.second;
      bestLen = kv.first.size();
      found = true;
    }
  }
  return best;
}

std::map<Name, double>&
PrefaceLuPolicy::getOracleRhoMap()
{
  static std::map<Name, double> rhos;
  return rhos;
}

void
PrefaceLuPolicy::SetOracleRho(const Name& prefix, double rho)
{
  getOracleRhoMap()[prefix] = rho;
}

void
PrefaceLuPolicy::ClearOracleRho()
{
  getOracleRhoMap().clear();
}

bool
PrefaceLuPolicy::tryOracleRho(const Name& name, double& rho)
{
  bool found = false;
  size_t bestLen = 0;
  for (const auto& kv : getOracleRhoMap()) {
    if (kv.first.isPrefixOf(name) && (!found || kv.first.size() >= bestLen)) {
      rho = kv.second;
      bestLen = kv.first.size();
      found = true;
    }
  }
  return found;
}

void
PrefaceLuPolicy::bumpPopularity(EntryInfo& info, time::steady_clock::TimePoint now)
{
  if (info.lastEventTime != time::steady_clock::TimePoint::min()) {
    double dt = toSeconds(time::duration_cast<time::nanoseconds>(now - info.lastEventTime));
    if (dt > 0) {
      double instantRate = 1.0 / dt;
      info.popularity = POPULARITY_EWMA_ALPHA * instantRate + (1 - POPULARITY_EWMA_ALPHA) * info.popularity;
    }
  }
  info.lastEventTime = now;
}

double
PrefaceLuPolicy::utilityOf(EntryRef i, const EntryInfo& info, time::steady_clock::TimePoint now) const
{
  double freshSeconds = toSeconds(time::duration_cast<time::nanoseconds>(i->getData().getFreshnessPeriod()));
  double elapsed = toSeconds(time::duration_cast<time::nanoseconds>(now - info.bornAt));
  double residual = std::max(0.0, freshSeconds - elapsed);
  double popularity;
  if (!tryOracleRho(i->getName(), popularity)) {
    popularity = info.popularity; // no SetOracleRho() registration: fall back to the EWMA
  }
  // CALU's duty-cycle term (Eq. lu): p^_i = 1 while the copy is of its producer's current
  // period (age since publication < T_D: the producer answered it), d_i once it is older.
  double belief = 1.0;
  if (periodSeconds() > 0.0 && capSeconds() > 0.0) {
    double age = capSeconds() - freshSeconds + elapsed;   // R_D - F + time in store
    if (age >= periodSeconds() - 1e-9) {
      belief = std::max(dutyCycle(i->getName()), 1e-9);
    }
  }
  return popularity * residual * linkWeight(i->getName()) / belief;
}

void
PrefaceLuPolicy::doAfterInsert(EntryRef i)
{
  auto now = time::steady_clock::now();
  EntryInfo info{now, time::steady_clock::TimePoint::min(), POPULARITY_PRIOR};

  if (this->getCs()->size() <= this->getLimit()) {
    // Eq. 12: cache has room, admit unconditionally
    m_info.emplace(i, info);
    return;
  }

  // Cs::insert() already added i to the table before calling us, so size() is one over
  // the limit; find the current worst *resident* (i is not in m_info yet) and decide
  // whether i's utility beats it (Eq. 11: evict-the-minimum admission).
  auto worstIt = m_info.end();
  double worstUtility = 0.0;
  for (auto it = m_info.begin(); it != m_info.end(); ++it) {
    double u = utilityOf(it->first, it->second, now);
    if (worstIt == m_info.end() || u < worstUtility) {
      worstIt = it;
      worstUtility = u;
    }
  }

  double newUtility = utilityOf(i, info, now);
  if (worstIt == m_info.end() || newUtility <= worstUtility) {
    // i itself loses the comparison: reject the newcomer, keep existing residents
    this->emitSignal(beforeEvict, i);
    return;
  }

  EntryRef worst = worstIt->first;
  m_info.erase(worstIt);
  m_info.emplace(i, info);
  this->emitSignal(beforeEvict, worst);
}

void
PrefaceLuPolicy::doAfterRefresh(EntryRef i)
{
  auto now = time::steady_clock::now();
  auto it = m_info.find(i);
  if (it == m_info.end()) {
    m_info.emplace(i, EntryInfo{now, time::steady_clock::TimePoint::min(), POPULARITY_PRIOR});
    return;
  }
  it->second.bornAt = now;
  bumpPopularity(it->second, now);
}

void
PrefaceLuPolicy::doBeforeErase(EntryRef i)
{
  m_info.erase(i);
}

void
PrefaceLuPolicy::doBeforeUse(EntryRef i)
{
  auto it = m_info.find(i);
  if (it == m_info.end()) {
    return;
  }
  bumpPopularity(it->second, time::steady_clock::now());
}

void
PrefaceLuPolicy::evictEntries()
{
  BOOST_ASSERT(this->getCs() != nullptr);
  auto now = time::steady_clock::now();
  while (this->getCs()->size() > this->getLimit()) {
    BOOST_ASSERT(!m_info.empty());
    auto worstIt = m_info.begin();
    double worstUtility = utilityOf(worstIt->first, worstIt->second, now);
    for (auto it = std::next(m_info.begin()); it != m_info.end(); ++it) {
      double u = utilityOf(it->first, it->second, now);
      if (u < worstUtility) {
        worstIt = it;
        worstUtility = u;
      }
    }
    EntryRef worst = worstIt->first;
    m_info.erase(worstIt);
    this->emitSignal(beforeEvict, worst);
  }
}

} // namespace preface
} // namespace cs
} // namespace nfd
