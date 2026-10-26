/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/*
 * The two conventional retention rules the caching evaluation compares Eq. 11 against:
 * LfuPolicy (frequency) and CfpcPolicy (Amadeo et al.'s "Caching Fresh and Popular Contents").
 * Structure follows cs-policy-preface.hpp / cs-policy-lru.hpp.
 */

#ifndef NFD_DAEMON_TABLE_CS_POLICY_RETENTION_HPP
#define NFD_DAEMON_TABLE_CS_POLICY_RETENTION_HPP

#include "cs-policy.hpp"

#include <deque>
#include <map>
#include <random>

namespace nfd {
namespace cs {
namespace preface {

/** \brief least-frequently-used retention
 *
 *  Residents are ranked by hits accrued *since admission*, and admission is unconditional,
 *  as in LRU. That detail is load-bearing: counting every issued request instead (including
 *  those arriving while the item was not resident) would hand the
 *  baseline a global popularity oracle, making it a different and much stronger rule -- one
 *  that ties CALU, which is a property of the instrumentation rather than of the policy.
 */
class LfuPolicy final : public Policy
{
public:
  LfuPolicy();

  static const std::string POLICY_NAME;

private:
  void doAfterInsert(EntryRef i) final;
  void doAfterRefresh(EntryRef i) final;
  void doBeforeErase(EntryRef i) final;
  void doBeforeUse(EntryRef i) final;
  void evictEntries() final;

  struct Info
  {
    uint64_t hits;   ///< hits since this copy was admitted
    uint64_t seq;    ///< admission order, used only to break ties deterministically
  };

  /// resident with the fewest hits since admission, ignoring \p exclude if given
  std::map<EntryRef, Info>::iterator
  leastUsed(EntryRef* exclude);

private:
  std::map<EntryRef, Info> m_hits;
  uint64_t m_seq = 0;
};

/** \brief Amadeo et al.'s Caching Fresh and Popular Contents
 *
 *  Admission is gated on popularity and freshness, replacement is LRU (as in that paper's own
 *  evaluation). Every T slots -- T being the shortest FreshnessPeriod in the catalogue -- the
 *  per-content request counts become an EWMA \c P_c, the popularity threshold becomes the EWMA
 *  of the *mean* count, and the freshness threshold the EWMA of the mean FreshnessPeriod.
 *
 *  A content is admitted when P_c >= Theta_P; a short-lived one (FP < Theta_F) is admitted with
 *  probability FP/Theta_F. Every content in these scenarios carries the same FreshnessPeriod,
 *  so that second gate never fires -- it is implemented for fidelity, not because it is
 *  exercised here.
 *
 *  Request counts have to be fed in from outside: a retention policy sees Content Store events
 *  only, and CFPC's popularity is over *all* requests, including the misses that never reach
 *  the store. The scenario calls NoteRequest() from the forwarder's CS hit/miss signals and
 *  Tick() on the interval boundary, mirroring how PrefaceLuPolicy is handed oracle rho.
 */
class CfpcPolicy final : public Policy
{
public:
  CfpcPolicy();

  static const std::string POLICY_NAME;

  /// one issued request for \p name, hit or miss
  static void
  NoteRequest(const Name& name);

  /// interval boundary: fold counts into the EWMAs and reset
  static void
  Tick();

  /// the catalogue's common FreshnessPeriod, in slots
  static void
  SetFreshnessSlots(double slots);

  static void
  Reset();

private:
  void doAfterInsert(EntryRef i) final;
  void doAfterRefresh(EntryRef i) final;
  void doBeforeErase(EntryRef i) final;
  void doBeforeUse(EntryRef i) final;
  void evictEntries() final;

  /// true if \p name clears the popularity and freshness gates
  static bool
  admits(const Name& name);

  std::map<EntryRef, time::steady_clock::TimePoint>::iterator
  leastRecentlyUsed();

private:
  std::map<EntryRef, time::steady_clock::TimePoint> m_lastUsed;
};


/** \brief Popularity-and-Freshness Caching (PFC), Kumar & Tiwari, Pervasive Mob. Comput. 109
 *         (2025) 102031.
 *
 *  An admission rule, not a ranking: a fetched Data is cached iff its popularity -- the count
 *  of its name in a FIFO request-history queue of size gamma*|C| (their Eq. 3) -- reaches a
 *  threshold that falls as the content gets fresher,
 *
 *      T(R_x) = beta * [ (1 - theta * F(C)) * (1 - eta * Norm(d(C))) ]        (their Eq. 5)
 *      F(C)   = (L - Age)/L  if Age < L, else 0                               (their Eq. 4)
 *      Norm   = d(C)/d(I)                                                     (their Eq. 6)
 *
 *  d(C)/d(I) is the hops the Data has travelled over the hops the Interest travelled. This
 *  scenario has one on-path cache, so that ratio is 1 and the distance factor is the constant
 *  (1 - eta); it is kept in the expression rather than folded away so the rule reads as
 *  published. Eviction is LRU over the admitted set, with expired copies (F = 0) taken first,
 *  which is the replacement behaviour the paper describes.
 */
class PfcPolicy final : public Policy
{
public:
  PfcPolicy();

  static const std::string POLICY_NAME;

  /// one issued request for \p name, hit or miss: pushed onto the request-history queue
  static void
  NoteRequest(const Name& name);

  /// the catalogue's common FreshnessPeriod, in slots (L in their Eq. 4)
  static void
  SetFreshnessSlots(double slots);

  /// request-history queue length, gamma * |C| (their Eq. 3)
  static void
  SetHistoryQueue(size_t entries);

  /// beta (scale), theta (freshness weight), eta (distance weight) of their Eq. 5
  static void
  SetCoefficients(double beta, double theta, double eta);

  static void
  Reset();

private:
  void doAfterInsert(EntryRef i) final;
  void doAfterRefresh(EntryRef i) final;
  void doBeforeErase(EntryRef i) final;
  void doBeforeUse(EntryRef i) final;
  void evictEntries() final;

  /// true if \p name's queue popularity reaches the freshness-adjusted threshold
  static bool
  admits(const Name& name);

  std::map<EntryRef, time::steady_clock::TimePoint>::iterator
  evictionVictim();

private:
  std::map<EntryRef, time::steady_clock::TimePoint> m_lastUsed;
};

} // namespace preface

using preface::CfpcPolicy;
using preface::PfcPolicy;
using preface::LfuPolicy;

} // namespace cs
} // namespace nfd

#endif // NFD_DAEMON_TABLE_CS_POLICY_RETENTION_HPP
