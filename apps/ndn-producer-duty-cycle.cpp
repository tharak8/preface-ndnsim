/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/**
 * DutyCycleProducer - see ndn-producer-duty-cycle.hpp for the model this implements.
 */

#include "ndn-producer-duty-cycle.hpp"

#include "ns3/log.h"
#include "ns3/double.h"
#include "ns3/string.h"
#include "ns3/simulator.h"

#include <cmath>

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
      .AddAttribute("PhaseOffset",
                    "Offset of this producer's duty-cycle boundaries from time 0: the on/off "
                    "state is redrawn at PhaseOffset + k * Period. The model draws an "
                    "independent phase per producer, uniform over the period; leaving this "
                    "at 0 puts every producer in lockstep, which the model never does",
                    TimeValue(Seconds(0.0)),
                    MakeTimeAccessor(&DutyCycleProducer::m_phaseOffset), MakeTimeChecker())
      .AddAttribute("WakeSchedule",
                    "How availability is scheduled inside a period: \"bernoulli\" (Assumption "
                    "3: one draw per period, held for the whole period -- the case the belief "
                    "update (2) is the exact posterior for), \"deterministic\" (awake for a "
                    "DutyCycle fraction of every period, at a fixed position) or \"jittered\" "
                    "(same, at a position redrawn uniformly each period). The last two are the "
                    "TSCH/LoRaWAN-class schedules Section III-B declares out of scope; they "
                    "hold long-run availability fixed and change only its structure, so the "
                    "arms stay comparable while the router's update is misspecified",
                    StringValue("bernoulli"),
                    MakeStringAccessor(&DutyCycleProducer::m_wakeSchedule),
                    MakeStringChecker())
      .AddAttribute("FreshnessClock",
                    "Where a Data's freshness counts from: \"publication\" (the period "
                    "boundary, Eq. rtof; FreshnessPeriod is what is left of Freshness) or "
                    "\"episode\" (the full Freshness from the moment the Data is sent)",
                    StringValue("publication"),
                    MakeStringAccessor(&DutyCycleProducer::m_freshnessClock),
                    MakeStringChecker())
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

  if (m_freshnessClock != "publication" && m_freshnessClock != "episode") {
    NS_FATAL_ERROR("FreshnessClock must be publication or episode, got: " << m_freshnessClock);
  }
  TimeValue cap;
  GetAttribute("Freshness", cap);
  m_freshnessCap = cap.Get();

  // The state drawn here covers the partial period before this producer's first boundary;
  // the first toggle lands on that boundary (PhaseOffset), every later one a Period apart.
  if (m_wakeSchedule == "bernoulli") {
    m_schedule = WakeSchedule::BERNOULLI;
  }
  else if (m_wakeSchedule == "deterministic") {
    m_schedule = WakeSchedule::DETERMINISTIC;
  }
  else if (m_wakeSchedule == "jittered") {
    m_schedule = WakeSchedule::JITTERED;
  }
  else {
    NS_FATAL_ERROR("WakeSchedule must be bernoulli, deterministic or jittered, got: "
                   << m_wakeSchedule);
  }

  Time first = m_phaseOffset > Seconds(0.0) ? m_phaseOffset : m_period;
  if (m_schedule == WakeSchedule::BERNOULLI) {
    m_on = m_dutyRand->GetValue() < m_dutyCycle;
    m_toggleEvent = Simulator::Schedule(first, &DutyCycleProducer::ToggleState, this);
  }
  else {
    // Availability is a window inside every period, not a coin flip about the whole period.
    m_on = false;
    m_toggleEvent = Simulator::Schedule(first, &DutyCycleProducer::StartWindow, this);
  }
}

void
DutyCycleProducer::StartWindow()
{
  // Awake for m_dutyCycle of this period, so long-run availability matches the Bernoulli
  // case exactly; what changes is that every period now contains a wake window, where under
  // Bernoulli a period is either wholly available or wholly unavailable. A probe that fails
  // therefore no longer means "probably off for the rest of the period", which is the
  // inference (2) encodes.
  Time onDur = m_period * m_dutyCycle;
  Time slack = m_period - onDur;
  Time start = (m_schedule == WakeSchedule::JITTERED && slack > Seconds(0.0))
                 ? slack * m_dutyRand->GetValue()
                 : Seconds(0.0);
  m_on = (start == Seconds(0.0));
  Simulator::Cancel(m_windowOn);
  Simulator::Cancel(m_windowOff);
  if (start > Seconds(0.0)) {
    m_windowOn = Simulator::Schedule(start, [this] { m_on = true; });
  }
  m_windowOff = Simulator::Schedule(start + onDur, [this] { m_on = false; });
  m_toggleEvent = Simulator::Schedule(m_period, &DutyCycleProducer::StartWindow, this);
}

void
DutyCycleProducer::StopApplication()
{
  NS_LOG_FUNCTION_NOARGS();
  Simulator::Cancel(m_toggleEvent);
  Simulator::Cancel(m_windowOn);
  Simulator::Cancel(m_windowOff);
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

  if (m_freshnessClock == "publication" && m_freshnessCap > Seconds(0.0)) {
    // Published at the boundary phase + k * period this period began on.
    int64_t k = static_cast<int64_t>(
      std::floor((Simulator::Now() - m_phaseOffset).GetDouble() / m_period.GetDouble()));
    Time published = m_phaseOffset + m_period * k;
    Time left = m_freshnessCap - (Simulator::Now() - published);
    SetAttribute("Freshness", TimeValue(left > Seconds(0.0) ? left : MilliSeconds(1)));
  }

  Producer::OnInterest(interest);
}

} // namespace ndn
} // namespace ns3
