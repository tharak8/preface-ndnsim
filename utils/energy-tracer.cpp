/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/**
 * EnergyTracer - see energy-tracer.hpp for what this integrates and why.
 */

#include "energy-tracer.hpp"

#include "ns3/ndnSIM/NFD/daemon/fw/maclarn-strategy.hpp"

#include "ns3/log.h"
#include "ns3/simulator.h"
#include "ns3/lr-wpan-net-device.h"

#include <fstream>

NS_LOG_COMPONENT_DEFINE("ndn.EnergyTracer");

namespace ns3 {
namespace ndn {

EnergyTracer::EnergyTracer(Ptr<Node> node, double currentSleepA, double currentIdleA,
                           double currentTxA, double voltage)
  : m_currentSleepA(currentSleepA)
  , m_currentIdleA(currentIdleA)
  , m_currentTxA(currentTxA)
  , m_voltage(voltage)
  , m_lastChangeTime(Simulator::Now())
  , m_lastState(IEEE_802_15_4_PHY_TRX_OFF)
{
  for (uint32_t i = 0; i < node->GetNDevices(); i++) {
    Ptr<LrWpanNetDevice> device = DynamicCast<LrWpanNetDevice>(node->GetDevice(i));
    if (device != nullptr) {
      m_phy = device->GetPhy();
      break;
    }
  }
  NS_ASSERT_MSG(m_phy != nullptr, "EnergyTracer: node has no LrWpanNetDevice to trace");

  // No public getter for the PHY's current state; devices start powered down before
  // association, so TRX_OFF (the constructor default) is the correct initial assumption. The
  // first real TrxStateValue change corrects m_lastState from there.
  m_phy->TraceConnectWithoutContext("TrxStateValue",
                                    MakeCallback(&EnergyTracer::OnTrxStateChange, this));
}

void
EnergyTracer::ConnectStrategy(nfd::fw::MaclarnStrategy& strategy)
{
  strategy.afterProbeSent.connect([this](const ::ndn::Name& name) { OnProbeSent(name); });
  strategy.afterProbeOutcome.connect(
    [this](const ::ndn::Name& name, bool answered) { OnProbeOutcome(name, answered); });
}

double
EnergyTracer::CurrentFor(LrWpanPhyEnumeration state) const
{
  switch (state) {
  case IEEE_802_15_4_PHY_TRX_OFF:
    return m_currentSleepA;
  case IEEE_802_15_4_PHY_BUSY_TX:
    return m_currentTxA;
  default:
    // RX_ON, BUSY_RX, TRX_OFF-pending, CCA-busy, etc.: radio is on and listening at minimum
    return m_currentIdleA;
  }
}

void
EnergyTracer::AccountElapsed()
{
  Time now = Simulator::Now();
  double dt = (now - m_lastChangeTime).GetSeconds();
  if (dt <= 0) {
    m_lastChangeTime = now;
    return;
  }

  double energy = dt * CurrentFor(m_lastState) * m_voltage;
  m_totalEnergyJ += energy;

  if (!m_openProbeEnergy.empty()) {
    double share = energy / m_openProbeEnergy.size();
    for (auto& entry : m_openProbeEnergy) {
      entry.second += share;
    }
  }

  m_lastChangeTime = now;
}

void
EnergyTracer::OnTrxStateChange(LrWpanPhyEnumeration oldState, LrWpanPhyEnumeration newState)
{
  AccountElapsed();
  m_lastState = newState;
}

void
EnergyTracer::OnProbeSent(const ::ndn::Name& name)
{
  m_openProbeEnergy[name] = 0.0;
}

void
EnergyTracer::OnProbeOutcome(const ::ndn::Name& name, bool answered)
{
  auto it = m_openProbeEnergy.find(name);
  if (it == m_openProbeEnergy.end()) {
    return;
  }

  if (answered) {
    m_answeredEnergyJ += it->second;
    m_probesAnswered++;
  }
  else {
    m_unansweredEnergyJ += it->second;
    m_probesUnanswered++;
  }
  m_openProbeEnergy.erase(it);
}

std::vector<Ptr<EnergyTracer>>
EnergyTracer::InstallAll(NodeContainer nodes, const std::string& file)
{
  std::vector<Ptr<EnergyTracer>> tracers;
  for (auto it = nodes.Begin(); it != nodes.End(); ++it) {
    tracers.push_back(Create<EnergyTracer>(*it));
  }

  Simulator::ScheduleDestroy([tracers, file, nodes]() {
    for (auto& tracer : tracers) {
      tracer->AccountElapsed(); // flush the final open segment before reading totals
    }

    std::ofstream out(file);
    out << "node\ttotalEnergyJ\tansweredEnergyJ\tunansweredEnergyJ\tprobesAnswered\t"
           "probesUnanswered\n";
    uint32_t i = 0;
    for (auto nodeIt = nodes.Begin(); nodeIt != nodes.End(); ++nodeIt, ++i) {
      auto& tracer = tracers[i];
      out << (*nodeIt)->GetId() << "\t" << tracer->GetTotalEnergyJ() << "\t"
          << tracer->GetAnsweredEnergyJ() << "\t" << tracer->GetUnansweredEnergyJ() << "\t"
          << tracer->GetProbesAnswered() << "\t" << tracer->GetProbesUnanswered() << "\n";
    }
  });

  return tracers;
}

} // namespace ndn
} // namespace ns3
