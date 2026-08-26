/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/**
 * ConsumerZipfBernoulli - a Zipf-popular consumer that issues Interests on a slotted Bernoulli
 * arrival process (Binomial(C, gamma*p_c) per-slot arrivals, at the per-consumer level: each
 * slot, flip one Bernoulli(SlotProbability) coin), ported from generate_arrivals() in
 * python_code/sim.py / MACLaRN_forwarding.ipynb.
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

protected:
  virtual void
  ScheduleNextPacket();

private:
  void
  SlotTick();

private:
  Time m_slotDuration;
  double m_slotProbability;
  Ptr<UniformRandomVariable> m_slotRand;
};

} // namespace ndn
} // namespace ns3

#endif // NDN_CONSUMER_ZIPF_BERNOULLI_H
