/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/**
 * ConsumerZipfBernoulli - see ndn-consumer-zipf-bernoulli.hpp for the model this implements.
 */

#include "ndn-consumer-zipf-bernoulli.hpp"

#include "ns3/log.h"
#include "ns3/simulator.h"
#include "ns3/double.h"
#include "ns3/boolean.h"

#include <limits>

NS_LOG_COMPONENT_DEFINE("ndn.ConsumerZipfBernoulli");

namespace ns3 {
namespace ndn {

NS_OBJECT_ENSURE_REGISTERED(ConsumerZipfBernoulli);

TypeId
ConsumerZipfBernoulli::GetTypeId(void)
{
  static TypeId tid =
    TypeId("ns3::ndn::ConsumerZipfBernoulli")
      .SetGroupName("Ndn")
      .SetParent<ConsumerZipfMandelbrot>()
      .AddConstructor<ConsumerZipfBernoulli>()
      .AddAttribute("SlotDuration", "Length of one discrete request-generation slot",
                    TimeValue(Seconds(1.0)),
                    MakeTimeAccessor(&ConsumerZipfBernoulli::m_slotDuration), MakeTimeChecker())
      .AddAttribute("SlotProbability",
                    "Per-slot probability that this consumer issues an Interest (gamma)",
                    DoubleValue(0.05),
                    MakeDoubleAccessor(&ConsumerZipfBernoulli::m_slotProbability),
                    MakeDoubleChecker<double>(0.0, 1.0))
      .AddAttribute("Retransmission",
                    "Re-queue an unanswered Interest for retransmission (ndn::Consumer's "
                    "default behaviour). False -- the default here -- matches the model, "
                    "which never retransmits from the consumer: an unfetched request is "
                    "unserved and the arrival process is unaffected",
                    BooleanValue(false),
                    MakeBooleanAccessor(&ConsumerZipfBernoulli::m_retransmission),
                    MakeBooleanChecker());
  return tid;
}

ConsumerZipfBernoulli::ConsumerZipfBernoulli()
  : m_slotRand(CreateObject<UniformRandomVariable>())
{
  NS_LOG_FUNCTION_NOARGS();
}

ConsumerZipfBernoulli::~ConsumerZipfBernoulli()
{
}

void
ConsumerZipfBernoulli::ScheduleNextPacket()
{
  // Kicks off the self-perpetuating slot-tick loop; a no-op after the first call since
  // SlotTick() always re-arms m_sendEvent for the next slot regardless of whether it sent.
  if (!m_sendEvent.IsRunning()) {
    m_sendEvent = Simulator::Schedule(m_firstTime ? Seconds(0.0) : m_slotDuration,
                                      &ConsumerZipfBernoulli::SlotTick, this);
    m_firstTime = false;
  }
}

void
ConsumerZipfBernoulli::SlotTick()
{
  if (m_active && m_slotRand->GetValue() < m_slotProbability) {
    SendPacket();
  }
  m_sendEvent = Simulator::Schedule(m_slotDuration, &ConsumerZipfBernoulli::SlotTick, this);
}

void
ConsumerZipfBernoulli::SendPacket()
{
  if (!m_active)
    return;

  NS_LOG_FUNCTION_NOARGS();

  uint32_t seq = std::numeric_limits<uint32_t>::max(); // invalid

  while (m_retxSeqs.size()) {
    seq = *m_retxSeqs.begin();
    m_retxSeqs.erase(m_retxSeqs.begin());
    break;
  }

  if (seq == std::numeric_limits<uint32_t>::max()) {
    if (m_seqMax != std::numeric_limits<uint32_t>::max() && m_seq >= m_seqMax) {
      return; // we are totally done
    }
    seq = ConsumerZipfMandelbrot::GetNextSeq(); // Zipf-Mandelbrot content draw, in [1, N]
    m_seq++;
  }

  shared_ptr<Name> nameWithSequence = make_shared<Name>(m_interestName);
  nameWithSequence->appendSequenceNumber(seq);

  shared_ptr<Interest> interest = make_shared<Interest>();
  interest->setNonce(m_rand->GetValue(0, std::numeric_limits<uint32_t>::max()));
  interest->setName(*nameWithSequence);
  interest->setCanBePrefix(false);
  // The model evicts a cached copy once its residual freshness hits 0, forcing a re-fetch
  // through the duty-cycle/link-loss process again -- regardless of cache pressure. Without
  // MustBeFresh, NFD's ContentStore instead keeps serving an *expired*
  // Data indefinitely once resident (cs-entry.cpp only refuses a stale match when the Interest
  // asks for freshness), which silently inflates SAT/HR whenever cache capacity is large
  // relative to the catalogue (see docs/CORRECTNESS.md, point 3).
  interest->setMustBeFresh(true);
  interest->setInterestLifetime(::ndn::time::milliseconds(m_interestLifeTime.GetMilliSeconds()));

  NS_LOG_INFO("> Interest for " << seq << ", Total: " << m_seq << ", face: " << m_face->getId());

  WillSendOutInterest(seq);

  m_transmittedInterests(interest, this, m_face);
  m_appLink->onReceiveInterest(*interest);
}

void
ConsumerZipfBernoulli::OnTimeout(uint32_t sequenceNumber)
{
  if (!m_retransmission) {
    // Drop it: no m_retxSeqs re-queue, so the next slot tick draws a fresh content and the
    // arrival process stays Binomial(C, gamma*p_c) as the model specifies. The RTT
    // sample is still invalidated the way ndn::Consumer::OnTimeout does it.
    m_rtt->IncreaseMultiplier();
    m_rtt->SentSeq(SequenceNumber32(sequenceNumber), 1);
    return;
  }
  ConsumerZipfMandelbrot::OnTimeout(sequenceNumber);
}

} // namespace ndn
} // namespace ns3
