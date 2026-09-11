/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/**
 * ConsumerZipfBernoulli - a Zipf-popular consumer that issues Interests on a slotted Bernoulli
 * arrival process (Binomial(C, gamma*p_c) per-slot arrivals, at the per-consumer level: each
 * slot, flip one Bernoulli(SlotProbability) coin). See docs/PreFACE.md for the model.
 *
 * Note: ConsumerZipfMandelbrot's own SendPacket()/ScheduleNextPacket() reschedule themselves via
 * *qualified* self-calls (e.g. "ConsumerZipfMandelbrot::ScheduleNextPacket();"), which bypasses
 * virtual dispatch to any override in a further-derived class. This class therefore does not
 * reuse ConsumerZipfMandelbrot::SendPacket()/ScheduleNextPacket() at all -- it only reuses the
 * inherited GetNextSeq() (Zipf-Mandelbrot content draw) and drives its own self-contained,
 * slot-ticking send loop.
 */

#ifndef NDN_CONSUMER_ZIPF_BERNOULLI_H
#define NDN_CONSUMER_ZIPF_BERNOULLI_H

#include "ns3/ndnSIM/model/ndn-common.hpp"

#include "ndn-consumer-zipf-mandelbrot.hpp"

#include "ns3/event-id.h"
#include "ns3/nstime.h"
#include "ns3/random-variable-stream.h"

namespace ns3 {
namespace ndn {

/**
 * @ingroup ndn-apps
 * @brief Zipf-Mandelbrot-popular consumer with slotted-Bernoulli (rather than inter-arrival)
 *        request timing.
 */
class ConsumerZipfBernoulli : public ConsumerZipfMandelbrot {
public:
  static TypeId
  GetTypeId(void);

  ConsumerZipfBernoulli();
  virtual ~ConsumerZipfBernoulli();

  virtual void
  SendPacket();

  /** \brief Drop an unanswered request instead of re-queueing it for retransmission.
   *
   *  The model has no consumer-side retransmission at all: a request that its episode never
   *  fetches (abandoned by the threshold rule, or expired after T_D) is simply unserved, and
   *  the next slot's arrivals are drawn fresh from Binomial(C, gamma*p_c) regardless.
   *  ndn::Consumer instead re-queues the sequence number forever, and
   *  SendPacket() drains m_retxSeqs *before* drawing a new content -- so a consumer with a
   *  backlog stops generating new demand, distorting the arrival process the whole model
   *  rests on, and every retransmission is also counted again as an issued Interest.
   *  Retransmission is off by default here for that reason; the router owns retries in this
   *  model (PrefaceStrategy re-probes a pending episode every slot until it fetches, gives
   *  up, or expires).
   */
  virtual void
  OnTimeout(uint32_t sequenceNumber);

protected:
  virtual void
  ScheduleNextPacket();

private:
  void
  SlotTick();

private:
  Time m_slotDuration;
  double m_slotProbability;
  bool m_retransmission;
  Ptr<UniformRandomVariable> m_slotRand;
};

} // namespace ndn
} // namespace ns3

#endif // NDN_CONSUMER_ZIPF_BERNOULLI_H
