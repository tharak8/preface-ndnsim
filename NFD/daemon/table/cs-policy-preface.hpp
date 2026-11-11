/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/*
 * PrefaceLuPolicy - popularity x residual-freshness ("LU") ContentStore replacement policy,
 * with an optional per-prefix channel-quality weight ("CALU"). Implements Eq. 11-12 and 18;
 * see docs/PreFACE.md for the model. Structure follows cs-policy-lru.hpp /
 * cs-policy-priority-fifo.hpp.
 */

#ifndef NFD_DAEMON_TABLE_CS_POLICY_PREFACE_HPP
#define NFD_DAEMON_TABLE_CS_POLICY_PREFACE_HPP

#include "cs-policy.hpp"

#include <map>

namespace nfd {
namespace cs {
namespace preface {

/** \brief popularity x residual-freshness ("LU"/"CALU") replacement policy
 *
 *  Admission/eviction utility for a resident is `popularity * residualFreshness * linkWeight`.
 *  `popularity` is the content's true popularity-weighted arrival rate when a scenario calls
 *  SetOracleRho() for the name's prefix (matching PrefaceStrategy::SetOracleInfo(), and for
 *  the same reason: the oracle-information variants are handed the true rate rather than an
 *  estimate of it), falling back to a locally estimated EWMA of the observed request rate for
 *  any name with no such registration.
 *  `linkWeight` defaults to 1.0 (plain LU, Eq. 12); a scenario may call SetLinkWeight()
 *  per-producer-prefix to enable the channel-aware CALU term (Eq. 18).
 */
class PrefaceLuPolicy final : public Policy
{
public:
  PrefaceLuPolicy();

public:
  static const std::string POLICY_NAME;

  /** \brief set the channel-aware weight applied to names under \p prefix (CALU's eps/n_i term)
   *  \note longest-prefix match is used when several weights could apply to a name
   */
  static void
  SetLinkWeight(const Name& prefix, double weight);

  static void
  ClearLinkWeights();

  /** \brief register producer i's duty cycle d_i for names under \p prefix (CALU's
   *         duty-cycle term)
   *
   *  A copy older than its producer's period (counted from publication) was fetched in an
   *  earlier period, so whether the producer is awake now is known only through d_i: the
   *  utility is then divided by d_i, the belief p^_i of Eq. lu. A copy of the current period
   *  has p^_i = 1 (the producer answered). Without a registration, or with no periods set,
   *  p^_i = 1 always.
   */
  static void
  SetDutyCycle(const Name& prefix, double d);

  /** \brief the duty-cycle period T_D and the freshness cap R_D, both in seconds, so that a
   *         copy's age since publication is R_D - FreshnessPeriod + time in store
   */
  static void
  SetPeriods(double periodSeconds, double capSeconds);

  /** \brief register content c's true, oracle-known popularity-weighted arrival rate
   *         for names under \p prefix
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

  static double
  dutyCycle(const Name& name);

  static std::map<Name, double>&
  getDutyCycles();

  static double&
  periodSeconds();

  static double&
  capSeconds();

  static bool
  tryOracleRho(const Name& name, double& rho);

  static std::map<Name, double>&
  getOracleRhoMap();

private:
  std::map<EntryRef, EntryInfo> m_info;

  static const double POPULARITY_EWMA_ALPHA;
  static const double POPULARITY_PRIOR;
};

} // namespace preface

using preface::PrefaceLuPolicy;

} // namespace cs
} // namespace nfd

#endif // NFD_DAEMON_TABLE_CS_POLICY_PREFACE_HPP
