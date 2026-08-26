/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/**
 * DutyCycleProducer - see ndn-producer-duty-cycle.hpp for the model this ports.
 */

#include "ndn-producer-duty-cycle.hpp"

#include "ns3/log.h"
#include "ns3/double.h"
#include "ns3/simulator.h"

NS_LOG_COMPONENT_DEFINE("ndn.DutyCycleProducer");

namespace ns3 {
namespace ndn {

NS_OBJECT_ENSURE_REGISTERED(DutyCycleProducer);

TypeId
DutyCycleProducer::GetTypeId(void)
{
  static TypeId tid =
    TypeId("ns3::ndn::DutyCycleProducer")
      .SetGroupName("Ndn")
      .SetParent<Producer>()
      .AddConstructor<DutyCycleProducer>()
      .AddAttribute("DutyCycle", "Probability that this producer is reachable during a period",
                    DoubleValue(0.7), MakeDoubleAccessor(&DutyCycleProducer::m_dutyCycle),
                    MakeDoubleChecker<double>(0.0, 1.0))
      .AddAttribute("Period", "Duty-cycle period length (redraw on/off state every Period)",
                    TimeValue(Seconds(1.0)), MakeTimeAccessor(&DutyCycleProducer::m_period),
                    MakeTimeChecker())
      .AddAttribute("LinkSuccessRate",
                    "Imposed per-Interest delivery probability (n_i), independent of and on "
                    "top of whatever the underlying NetDevice/channel already did",
                    DoubleValue(1.0), MakeDoubleAccessor(&DutyCycleProducer::m_linkSuccessRate),
                    MakeDoubleChecker<double>(0.0, 1.0));
  return tid;
}

DutyCycleProducer::DutyCycleProducer()
  : m_on(true)
  , m_dutyRand(CreateObject<UniformRandomVariable>())
  , m_linkRand(CreateObject<UniformRandomVariable>())
{
  NS_LOG_FUNCTION_NOARGS();
}

void
DutyCycleProducer::StartApplication()
{
  NS_LOG_FUNCTION_NOARGS();
  Producer::StartApplication();

  m_on = m_dutyRand->GetValue() < m_dutyCycle;
  m_toggleEvent = Simulator::Schedule(m_period, &DutyCycleProducer::ToggleState, this);
}

void
DutyCycleProducer::StopApplication()
{
  NS_LOG_FUNCTION_NOARGS();
  Simulator::Cancel(m_toggleEvent);
  Producer::StopApplication();
}

void
DutyCycleProducer::ToggleState()
{
  m_on = m_dutyRand->GetValue() < m_dutyCycle;
  NS_LOG_DEBUG("node(" << GetNode()->GetId() << ") duty-cycle state -> " << (m_on ? "on" : "off"));
  m_toggleEvent = Simulator::Schedule(m_period, &DutyCycleProducer::ToggleState, this);
}

void
DutyCycleProducer::OnInterest(shared_ptr<const Interest> interest)
{
  if (!m_on) {
    NS_LOG_DEBUG("node(" << GetNode()->GetId() << ") off-duty, dropping Interest: "
                 << interest->getName());
    return;
  }

  if (m_linkSuccessRate < 1.0 && m_linkRand->GetValue() >= m_linkSuccessRate) {
    NS_LOG_DEBUG("node(" << GetNode()->GetId() << ") imposed link loss, dropping Interest: "
                 << interest->getName());
    return;
  }

  Producer::OnInterest(interest);
}

} // namespace ndn
} // namespace ns3
