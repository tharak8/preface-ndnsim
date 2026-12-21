/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/*
 * Copyright (c) 2014-2021,  Regents of the University of California,
 *                           Arizona Board of Regents,
 *                           Colorado State University,
 *                           University Pierre & Marie Curie, Sorbonne University,
 *                           Washington University in St. Louis,
 *                           Beijing Institute of Technology,
 *                           The University of Memphis.
 *
 * This file is part of NFD (Named Data Networking Forwarding Daemon).
 * See AUTHORS.md for complete list of NFD authors and contributors.
 *
 * NFD is free software: you can redistribute it and/or modify it under the terms
 * of the GNU General Public License as published by the Free Software Foundation,
 * either version 3 of the License, or (at your option) any later version.
 *
 * NFD is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY;
 * without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR
 * PURPOSE.  See the GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License along with
 * NFD, e.g., in COPYING.md file.  If not, see <http://www.gnu.org/licenses/>.
 */

#include "best-route-strategy.hpp"
#include "algorithm.hpp"
#include "one-shot.hpp"

#include <boost/lexical_cast.hpp>
#include "common/logger.hpp"

namespace nfd {
namespace fw {

NFD_LOG_INIT(BestRouteStrategy);
NFD_REGISTER_STRATEGY(BestRouteStrategy);

const time::milliseconds BestRouteStrategy::RETX_SUPPRESSION_INITIAL(10);
const time::milliseconds BestRouteStrategy::RETX_SUPPRESSION_MAX(250);

/** \brief the retransmission-suppression interval this instance should use
 *
 *  Upstream fixes it at RETX_SUPPRESSION_INITIAL..RETX_SUPPRESSION_MAX and rejects every
 *  parameter. That interval is BestRoute's only energy knob -- it decides how often an
 *  aggregated, still-unsatisfied Interest is forwarded again -- and the evaluation sweeps it
 *  to trace BestRoute's energy/service trade-off, which is not otherwise reachable from a
 *  scenario.
 *
 *  An instance named without parameters gets exactly the upstream values, so the "as deployed"
 *  operating points still measure stock behaviour. RetxSuppressionExponential holds const
 *  members and so cannot be assigned after construction, which is why this is a free function
 *  called from the member-initialiser list rather than a setter.
 */
BestRouteStrategy::RetxParams
BestRouteStrategy::retxParams(const Name& name)
{
  RetxParams out{RETX_SUPPRESSION_INITIAL, RETX_SUPPRESSION_MAX};
  for (const auto& component : parseInstanceName(name).parameters) {
    std::string param(reinterpret_cast<const char*>(component.value()), component.value_size());
    auto sep = param.find('~');
    if (sep == std::string::npos) {
      NDN_THROW(std::invalid_argument("Format is <parameter>~<value>"));
    }
    std::string key = param.substr(0, sep), value = param.substr(sep + 1);
    try {
      if (key == "retx-initial") {
        out.initial = time::milliseconds(boost::lexical_cast<int64_t>(value));
      }
      else if (key == "retx-max") {
        out.max = time::milliseconds(boost::lexical_cast<int64_t>(value));
      }
      else {
        NDN_THROW(std::invalid_argument("Parameter should be retx-initial or retx-max"));
      }
    }
    catch (const boost::bad_lexical_cast&) {
      NDN_THROW(std::invalid_argument("Invalid value for " + key + ": " + value));
    }
  }
  out.max = std::max(out.max, out.initial);
  return out;
}

BestRouteStrategy::BestRouteStrategy(Forwarder& forwarder, const Name& name)
  : Strategy(forwarder)
  , ProcessNackTraits(this)
  , m_retxSuppression(retxParams(name).initial,
                      RetxSuppressionExponential::DEFAULT_MULTIPLIER,
                      retxParams(name).max)
{
  ParsedInstanceName parsed = parseInstanceName(name);
  if (parsed.version && *parsed.version != getStrategyName()[-1].toVersion()) {
    NDN_THROW(std::invalid_argument(
      "BestRouteStrategy does not support version " + to_string(*parsed.version)));
  }
  this->setInstanceName(makeInstanceName(name, getStrategyName()));
}

const Name&
BestRouteStrategy::getStrategyName()
{
  static const auto strategyName = Name("/localhost/nfd/strategy/best-route").appendVersion(5);
  return strategyName;
}

void
BestRouteStrategy::afterReceiveInterest(const Interest& interest, const FaceEndpoint& ingress,
                                        const shared_ptr<pit::Entry>& pitEntry)
{
  if (one_shot::enabled()) {
    // One probe per PIT entry, and the entry ends with its producer's period (one-shot.hpp).
    this->setExpiryTimer(pitEntry, one_shot::untilPeriodEnd(pitEntry->getName()));
    if (one_shot::alreadyForwarded(*pitEntry)) {
      NFD_LOG_DEBUG(interest << " from=" << ingress << " one-shot: already forwarded");
      return;
    }
  }

  RetxSuppressionResult suppression = m_retxSuppression.decidePerPitEntry(*pitEntry);
  if (suppression == RetxSuppressionResult::SUPPRESS) {
    NFD_LOG_DEBUG(interest << " from=" << ingress << " suppressed");
    return;
  }

  const fib::Entry& fibEntry = this->lookupFib(*pitEntry);
  const fib::NextHopList& nexthops = fibEntry.getNextHops();
  auto it = nexthops.end();

  if (suppression == RetxSuppressionResult::NEW) {
    // forward to nexthop with lowest cost except downstream
    it = std::find_if(nexthops.begin(), nexthops.end(), [&] (const auto& nexthop) {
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

    Face& outFace = it->getFace();
    NFD_LOG_DEBUG(interest << " from=" << ingress << " newPitEntry-to=" << outFace.getId());
    this->sendInterest(interest, outFace, pitEntry);
    return;
  }

  // find an unused upstream with lowest cost except downstream
  it = std::find_if(nexthops.begin(), nexthops.end(),
                    [&, now = time::steady_clock::now()] (const auto& nexthop) {
                      return isNextHopEligible(ingress.face, interest, nexthop, pitEntry, true, now);
                    });

  if (it != nexthops.end()) {
    Face& outFace = it->getFace();
    this->sendInterest(interest, outFace, pitEntry);
    NFD_LOG_DEBUG(interest << " from=" << ingress << " retransmit-unused-to=" << outFace.getId());
    return;
  }

  // find an eligible upstream that is used earliest
  it = findEligibleNextHopWithEarliestOutRecord(ingress.face, interest, nexthops, pitEntry);
  if (it == nexthops.end()) {
    NFD_LOG_DEBUG(interest << " from=" << ingress << " retransmitNoNextHop");
  }
  else {
    Face& outFace = it->getFace();
    this->sendInterest(interest, outFace, pitEntry);
    NFD_LOG_DEBUG(interest << " from=" << ingress << " retransmit-retry-to=" << outFace.getId());
  }
}

void
BestRouteStrategy::afterReceiveNack(const lp::Nack& nack, const FaceEndpoint& ingress,
                                    const shared_ptr<pit::Entry>& pitEntry)
{
  this->processNack(nack, ingress.face, pitEntry);
}

} // namespace fw
} // namespace nfd
