/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
#include "cs-policy-retention.hpp"
#include "cs.hpp"

namespace nfd {
namespace cs {
namespace preface {

// ---------------------------------------------------------------------------------------
// LFU
// ---------------------------------------------------------------------------------------
const std::string LfuPolicy::POLICY_NAME = "preface-lfu";
NFD_REGISTER_CS_POLICY(LfuPolicy);

LfuPolicy::LfuPolicy()
  : Policy(POLICY_NAME)
{
}

std::map<Policy::EntryRef, LfuPolicy::Info>::iterator
LfuPolicy::leastUsed(EntryRef* exclude)
{
  auto worst = m_hits.end();
  for (auto it = m_hits.begin(); it != m_hits.end(); ++it) {
    if (exclude != nullptr && it->first == *exclude) {
      continue;
    }
    // ties break towards the copy admitted first, matching a min() over an
    // insertion-ordered dict; without it the tie is broken by iterator order, which is
    // arbitrary here and would make eviction depend on allocator addresses.
    if (worst == m_hits.end() || it->second.hits < worst->second.hits
        || (it->second.hits == worst->second.hits && it->second.seq < worst->second.seq)) {
      worst = it;
    }
  }
  return worst;
}

void
LfuPolicy::doAfterInsert(EntryRef i)
{
  // Admission is unconditional, and the eviction candidate is the worst *existing* resident --
  // never the newcomer. That distinction is the whole policy: a new copy arrives with zero
  // hits, so a rule that ranked it alongside the residents would evict it immediately, every
  // time, and the store would never register a single hit. Measured: doing so gave HR = 0.
  if (this->getCs()->size() > this->getLimit()) {
    auto worst = leastUsed(&i);
    if (worst != m_hits.end()) {
      EntryRef ref = worst->first;
      m_hits.erase(worst);
      m_hits[i] = Info{0, ++m_seq};
      this->emitSignal(beforeEvict, ref);
      return;
    }
  }
  m_hits[i] = Info{0, ++m_seq};
  this->evictEntries();
}

void
LfuPolicy::doAfterRefresh(EntryRef i)
{
  // a refreshed copy is a *new* copy of the content: it is re-admitted and, when it was
  // not resident, resets its count. It is resident here by definition, so the count stands.
  m_hits.emplace(i, Info{0, ++m_seq});
}

void
LfuPolicy::doBeforeErase(EntryRef i)
{
  m_hits.erase(i);
}

void
LfuPolicy::doBeforeUse(EntryRef i)
{
  auto it = m_hits.find(i);
  if (it != m_hits.end()) {
    ++it->second.hits;
  }
}

void
LfuPolicy::evictEntries()
{
  BOOST_ASSERT(this->getCs() != nullptr);
  while (this->getCs()->size() > this->getLimit()) {
    BOOST_ASSERT(!m_hits.empty());
    auto worst = leastUsed(nullptr);
    EntryRef ref = worst->first;
    m_hits.erase(worst);
    this->emitSignal(beforeEvict, ref);
  }
}

// ---------------------------------------------------------------------------------------
// CFPC
// ---------------------------------------------------------------------------------------
const std::string CfpcPolicy::POLICY_NAME = "preface-cfpc";
NFD_REGISTER_CS_POLICY(CfpcPolicy);

namespace {

/// Amadeo et al. fix the EWMA weight at 0.125.
constexpr double CFPC_ALPHA = 0.125;

/** CFPC's popularity/freshness state.
 *
 *  Static, like PrefaceLuPolicy's oracle-rho registry and for the same reason: these scenarios
 *  have exactly one router, and the alternative (threading a context object through NFD's
 *  policy factory) buys nothing here. It is reset between runs by Reset().
 */
struct CfpcState
{
  std::map<Name, uint64_t> countsThisInterval;   // requests this interval, per name
  std::map<Name, double> popularity;             // EWMA popularity, per name
  uint64_t totalThisInterval = 0;                // requests this interval, all names
  double thresholdPop = 0.0;                     // EWMA of the mean request count
  double thresholdFresh = 0.0;                   // EWMA of the mean freshness period
  double freshnessSlots = 0.0;                   // the catalogue's residual cap, in slots
  std::mt19937 rng{20260829};                    // only the short-lived-content gate uses this
};

CfpcState&
state()
{
  static CfpcState s;
  return s;
}

} // namespace

CfpcPolicy::CfpcPolicy()
  : Policy(POLICY_NAME)
{
}

void
CfpcPolicy::NoteRequest(const Name& name)
{
  auto& s = state();
  ++s.countsThisInterval[name];
  ++s.totalThisInterval;
}

void
CfpcPolicy::SetFreshnessSlots(double slots)
{
  state().freshnessSlots = slots;
}

void
CfpcPolicy::Reset()
{
  state() = CfpcState{};
}

void
CfpcPolicy::Tick()
{
  auto& s = state();
  const size_t m = s.countsThisInterval.size();
  for (const auto& kv : s.countsThisInterval) {
    double prev = 0.0;
    auto it = s.popularity.find(kv.first);
    if (it != s.popularity.end()) {
      prev = it->second;
    }
    s.popularity[kv.first] = (1 - CFPC_ALPHA) * prev + CFPC_ALPHA * static_cast<double>(kv.second);
  }
  // "CT eviction when P reaches 0" -- a content nobody has asked for in a long time drops out
  for (auto it = s.popularity.begin(); it != s.popularity.end();) {
    it = it->second <= 0.0 ? s.popularity.erase(it) : std::next(it);
  }
  double meanCount = m > 0 ? static_cast<double>(s.totalThisInterval) / m : 0.0;
  s.thresholdPop = (1 - CFPC_ALPHA) * s.thresholdPop + CFPC_ALPHA * meanCount;
  // every content carries the same FreshnessPeriod here, so the mean is it
  s.thresholdFresh = (1 - CFPC_ALPHA) * s.thresholdFresh + CFPC_ALPHA * s.freshnessSlots;
  s.countsThisInterval.clear();
  s.totalThisInterval = 0;
}

bool
CfpcPolicy::admits(const Name& name)
{
  auto& s = state();
  auto it = s.popularity.find(name);
  double p = it == s.popularity.end() ? 0.0 : it->second;
  if (p < s.thresholdPop) {
    return false;                                  // not popular: not cached
  }
  const double fp = s.freshnessSlots;
  if (s.thresholdFresh > 0 && fp < s.thresholdFresh) {
    // short-lived: admitted with probability FP/Theta_F
    std::uniform_real_distribution<double> u(0.0, 1.0);
    if (u(s.rng) > fp / s.thresholdFresh) {
      return false;
    }
  }
  return true;
}

std::map<Policy::EntryRef, time::steady_clock::TimePoint>::iterator
CfpcPolicy::leastRecentlyUsed()
{
  auto worst = m_lastUsed.begin();
  for (auto it = std::next(m_lastUsed.begin()); it != m_lastUsed.end(); ++it) {
    if (it->second < worst->second) {
      worst = it;
    }
  }
  return worst;
}

void
CfpcPolicy::doAfterInsert(EntryRef i)
{
  auto now = time::steady_clock::now();
  if (this->getCs()->size() > this->getLimit() && !admits(i->getName())) {
    // Cs::insert() has already put i in the table, so rejecting the newcomer means evicting
    // it again -- the same shape PrefaceLuPolicy's conditional admission uses.
    this->emitSignal(beforeEvict, i);
    return;
  }
  m_lastUsed[i] = now;
  this->evictEntries();
}

void
CfpcPolicy::doAfterRefresh(EntryRef i)
{
  m_lastUsed[i] = time::steady_clock::now();
}

void
CfpcPolicy::doBeforeErase(EntryRef i)
{
  m_lastUsed.erase(i);
}

void
CfpcPolicy::doBeforeUse(EntryRef i)
{
  m_lastUsed[i] = time::steady_clock::now();
}

void
CfpcPolicy::evictEntries()
{
  BOOST_ASSERT(this->getCs() != nullptr);
  while (this->getCs()->size() > this->getLimit()) {
    BOOST_ASSERT(!m_lastUsed.empty());
    auto worst = leastRecentlyUsed();
    EntryRef ref = worst->first;
    m_lastUsed.erase(worst);
    this->emitSignal(beforeEvict, ref);
  }
}

} // namespace preface
} // namespace cs
} // namespace nfd
