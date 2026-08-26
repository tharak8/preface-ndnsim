/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/**
 * DutyCycleProducer - a Producer that is only reachable while "on", toggling on/off on a
 * recurring schedule. Ports the duty-cycle background process (Assumption 2, producer_state())
 * from python_code/MACLaRN_forwarding.ipynb into an ndnSIM app.
 */

#ifndef NDN_PRODUCER_DUTY_CYCLE_H
#define NDN_PRODUCER_DUTY_CYCLE_H

#include "ns3/ndnSIM/model/ndn-common.hpp"

#include "ndn-producer.hpp"

#include "ns3/event-id.h"
#include "ns3/nstime.h"
#include "ns3/random-variable-stream.h"

namespace ns3 {
namespace ndn {

/**
 * @ingroup ndn-apps
 * @brief A Producer that ignores Interests while "off", redrawing its on/off state
 *        ~Bernoulli(DutyCycle) once per Period, independently of when it is probed. Also drops
 *        each arriving Interest independently with probability 1 - LinkSuccessRate: on a
 *        wireless medium shared with other producers (contention -- collisions, backoff, real
 *        loss -- already happens at the MAC/PHY layer below), this is the plan's imposed,
 *        held-constant n_i, layered on top so link quality stays identical to the Python run
 *        and only contention is new physics (see can-we-address-the-cozy-acorn.md, Sec. 2).
 */
class DutyCycleProducer : public Producer {
public:
  static TypeId
  GetTypeId(void);

  DutyCycleProducer();

  virtual void
  OnInterest(shared_ptr<const Interest> interest);

protected:
  virtual void
  StartApplication();

  virtual void
  StopApplication();

private:
  void
  ToggleState();

private:
  double m_dutyCycle;
  Time m_period;
  double m_linkSuccessRate;
  bool m_on;
  Ptr<UniformRandomVariable> m_dutyRand;
  Ptr<UniformRandomVariable> m_linkRand;
  EventId m_toggleEvent;
};

} // namespace ndn
} // namespace ns3

#endif // NDN_PRODUCER_DUTY_CYCLE_H
