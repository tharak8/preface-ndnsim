/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/*
 * MaclarnLuPolicy - popularity x residual-freshness ("LU") ContentStore replacement policy,
 * with an optional per-prefix channel-quality weight ("CALU"), ported from
 * python_code/2026_Forwarding/pacer/engine.py's _admit_to_cache() / _retention_utility()
 * (Eq. 11-12, 18) -- see MaclarnStrategy's header comment for why that file, not
 * python_code/MACLaRN_forwarding.ipynb, is the authoritative reference. This file is part of
 * the ndnSIM MACLaRN example; it follows the structure of cs-policy-lru.hpp/
 * cs-policy-priority-fifo.hpp.
 */

#ifndef NFD_DAEMON_TABLE_CS_POLICY_MACLARN_HPP
#define NFD_DAEMON_TABLE_CS_POLICY_MACLARN_HPP

#include "cs-policy.hpp"

#include <map>

namespace nfd {
namespace cs {
namespace maclarn {

/** \brief popularity x residual-freshness ("LU"/"CALU") replacement policy
 *
 *  Admission/eviction utility for a resident is `popularity * residualFreshness * linkWeight`.
 *  `popularity` is world.RHO[c] -- pacer/engine.py's oracle-known, true popularity-weighted
 *  arrival rate -- when a scenario calls SetOracleRho() for the name's prefix (matching
 *  MaclarnStrategy::SetOracleInfo(), and for the same reason: engine.py's ORACLE/ FRESH
 *  policies are handed world.RHO directly, not an estimate of it), falling back to a locally
 *  estimated EWMA of the observed request rate for any name with no such registration.
 *  `linkWeight` defaults to 1.0 (plain LU, Eq. 12); a scenario may call SetLinkWeight()
 *  per-producer-prefix to enable the channel-aware CALU term (Eq. 18).
 */
class MaclarnLuPolicy final : public Policy
{
public:
  MaclarnLuPolicy();

public:
  static const std::string POLICY_NAME;

  /** \brief set the channel-aware weight applied to names under \p prefix (CALU's eps/n_i term)
   *  \note longest-prefix match is used when several weights could apply to a name
   */
  static void
  SetLinkWeight(const Name& prefix, double weight);

  static void
  ClearLinkWeights();

  /** \brief register content c's true, oracle-known popularity-weighted arrival rate
   *         (world.RHO[c] in pacer/engine.py) for names under \p prefix
   *  \note longest-prefix match, same as SetLinkWeight()
   */
  static void
  SetOracleRho(const Name& prefix, double rho);

  static void
  ClearOracleRho();

private:
  struct EntryInfo
  {
    time::steady_clock::TimePoint bornAt;       // when this copy was (re)admitted
    time::steady_clock::TimePoint lastEventTime; // for the popularity EWMA
    double popularity;
  };

  void
  doAfterInsert(EntryRef i) final;

  void
  doAfterRefresh(EntryRef i) final;

  void
  doBeforeErase(EntryRef i) final;

  void
  doBeforeUse(EntryRef i) final;

  void
  evictEntries() final;

private:
  void
  bumpPopularity(EntryInfo& info, time::steady_clock::TimePoint now);

  double
  utilityOf(EntryRef i, const EntryInfo& info, time::steady_clock::TimePoint now) const;

  static double
  linkWeight(const Name& name);

  static std::map<Name, double>&
  getLinkWeights();

  static bool
  tryOracleRho(const Name& name, double& rho);

  static std::map<Name, double>&
  getOracleRhoMap();

private:
  std::map<EntryRef, EntryInfo> m_info;

  static const double POPULARITY_EWMA_ALPHA;
  static const double POPULARITY_PRIOR;
};

} // namespace maclarn

using maclarn::MaclarnLuPolicy;

} // namespace cs
} // namespace nfd

#endif // NFD_DAEMON_TABLE_CS_POLICY_MACLARN_HPP
