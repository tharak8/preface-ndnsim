/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/**
 * EnergyTracer - hand-rolled radio energy integration for the MACLaRN lr-wpan contention run
 * (can-we-address-the-cozy-acorn.md, Sec. 1's "EnergyTracer").
 *
 * ns-3's lr-wpan module has no first-class energy model (unlike wifi's WifiRadioEnergyModel),
 * so this hooks LrWpanPhy's "TrxStateValue" trace directly and integrates time-in-state x
 * current x voltage itself. Two outputs, matching the plan:
 *
 *  - GetTotalEnergyJ() -- total energy for the node's radio, for the matched-energy comparison
 *    across arms (Verification step 5).
 *  - GetAnsweredEnergyJ()/GetUnansweredEnergyJ() -- energy attributed to answered vs.
 *    unanswered probes, i.e. a *measured* e^N/e^R (Verification step 4), when connected to a
 *    MaclarnStrategy via ConnectStrategy(). Attribution approximation: while >1 probe is
 *    outstanding on this radio at once, each PHY-active time segment is split evenly across
 *    the currently-open probes -- a real single radio can't be doing two things at once, but
 *    which *content* it's momentarily serving isn't separable from the state trace alone. This
 *    only matters when probeBudget > 1 lets multiple probes overlap; it is exact whenever at
 *    most one probe is outstanding.
 */

#ifndef NDN_ENERGY_TRACER_H
#define NDN_ENERGY_TRACER_H

#include "ns3/ndnSIM/model/ndn-common.hpp"

#include "ns3/simple-ref-count.h"
#include "ns3/node.h"
#include "ns3/node-container.h"
#include "ns3/lr-wpan-phy.h"

#include <ndn-cxx/name.hpp>

#include <unordered_map>
#include <vector>

namespace nfd {
namespace fw {
class MaclarnStrategy;
} // namespace fw
} // namespace nfd

namespace ns3 {
namespace ndn {

class EnergyTracer : public SimpleRefCount<EnergyTracer> {
public:
  /**
   * @param node          node whose (single) LrWpanNetDevice's PHY is traced
   * @param currentSleepA radio current draw while TRX_OFF (asleep), in amps
   * @param currentIdleA  radio current draw while RX_ON (idle-listening/receiving), in amps
   * @param currentTxA    radio current draw while BUSY_TX (transmitting), in amps
   * @param voltage       supply voltage, in volts
   *
   * Defaults are a typical 802.15.4 transceiver's (TI CC2420-class) datasheet figures at 3.0V:
   * ~0.02mA sleep, ~18.8mA idle/rx, ~17.4mA tx.
   */
  explicit EnergyTracer(Ptr<Node> node, double currentSleepA = 0.02e-3,
                        double currentIdleA = 18.8e-3, double currentTxA = 17.4e-3,
                        double voltage = 3.0);

  /**
   * @brief Wire this tracer's probe-outcome attribution to a live MaclarnStrategy instance.
   *        Only meaningful for the router's tracer -- producers don't run MaclarnStrategy.
   */
  void
  ConnectStrategy(nfd::fw::MaclarnStrategy& strategy);

  double
  GetTotalEnergyJ() const
  {
    return m_totalEnergyJ;
  }

  double
  GetAnsweredEnergyJ() const
  {
    return m_answeredEnergyJ;
  }

  double
  GetUnansweredEnergyJ() const
  {
    return m_unansweredEnergyJ;
  }

  uint64_t
  GetProbesAnswered() const
  {
    return m_probesAnswered;
  }

  uint64_t
  GetProbesUnanswered() const
  {
    return m_probesUnanswered;
  }

  /**
   * @brief Install one EnergyTracer per node (each node's first LrWpanNetDevice), flush any
   *        in-flight state segment at simulation end, then write one CSV row per node to
   *        `file`: node,totalEnergyJ,answeredEnergyJ,unansweredEnergyJ,probesAnswered,
   *        probesUnanswered. Returns the tracer instances (kept alive by the caller).
   */
  static std::vector<Ptr<EnergyTracer>>
  InstallAll(NodeContainer nodes, const std::string& file);

private:
  void
  OnTrxStateChange(LrWpanPhyEnumeration oldState, LrWpanPhyEnumeration newState);

  void
  OnProbeSent(const ::ndn::Name& name);

  void
  OnProbeOutcome(const ::ndn::Name& name, bool answered);

  double
  CurrentFor(LrWpanPhyEnumeration state) const;

  // Accounts the just-ended segment [m_lastChangeTime, now) at m_lastState's current draw into
  // m_totalEnergyJ, splitting it across any currently-open probes too. Called both on every
  // state change and once more at simulation end (Simulator::Destroy time) to flush the tail.
  void
  AccountElapsed();

private:
  Ptr<LrWpanPhy> m_phy;
  double m_currentSleepA;
  double m_currentIdleA;
  double m_currentTxA;
  double m_voltage;

  Time m_lastChangeTime;
  LrWpanPhyEnumeration m_lastState;

  double m_totalEnergyJ = 0.0;
  double m_answeredEnergyJ = 0.0;
  double m_unansweredEnergyJ = 0.0;
  uint64_t m_probesAnswered = 0;
  uint64_t m_probesUnanswered = 0;

  // name -> energy (J) attributed to that outstanding probe so far
  std::unordered_map<::ndn::Name, double> m_openProbeEnergy;
};

} // namespace ndn
} // namespace ns3

#endif // NDN_ENERGY_TRACER_H
