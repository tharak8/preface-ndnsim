/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/**
 * DutyCycleProducer - a Producer that is only reachable while "on", toggling on/off on a
 * recurring schedule. Implements the duty-cycle background process of Assumption 2; see
 * docs/PreFACE.md for the model.
 */

#ifndef NDN_PRODUCER_DUTY_CYCLE_H
#define NDN_PRODUCER_DUTY_CYCLE_H

#include "ns3/ndnSIM/model/ndn-common.hpp"

#include "ndn-producer.hpp"

#include "ns3/event-id.h"
#include "ns3/nstime.h"
#include "ns3/random-variable-stream.h"

#include <string>

namespace ns3 {
namespace ndn {

/**
 * @ingroup ndn-apps
 * @brief A Producer that ignores Interests while "off", redrawing its on/off state
 *        ~Bernoulli(DutyCycle) once per Period, independently of when it is probed. Also drops
 *        each arriving Interest independently with probability 1 - LinkSuccessRate: on a
 *        wireless medium shared with other producers (contention -- collisions, backoff, real
 *        loss -- already happens at the MAC/PHY layer below), this is the plan's imposed,
 *        held-constant n_i, layered on top so link quality stays identical to the
 *        point-to-point scenario and only contention is new physics.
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

public:
  /// How the producer's availability is scheduled within a period.
  ///
  /// BERNOULLI is Assumption 3: one draw per period, held for the whole period, independent
  /// across periods. It is what makes the router's belief update (2) an exact posterior.
  ///
  /// DETERMINISTIC and JITTERED are the misspecification Section III-B names and does not
  /// evaluate: the producer is awake for a DutyCycle fraction of *every* period, at a fixed
  /// (DETERMINISTIC) or per-period uniformly redrawn (JITTERED) position within it. Long-run
  /// availability is unchanged, so the arms are still comparable, but "off for this whole
  /// period" is no longer a state the world has, and a failed probe no longer carries the
  /// evidence (2) assumes it does. This is the TSCH/LoRaWAN-class schedule the paper is
  /// explicit about not covering.
  enum class WakeSchedule { BERNOULLI, DETERMINISTIC, JITTERED };

private:
  void
  ToggleState();

  /// DETERMINISTIC/JITTERED: open one wake window inside the current period, then re-arm.
  void
  StartWindow();

private:
  double m_dutyCycle;
  std::string m_wakeSchedule;
  WakeSchedule m_schedule = WakeSchedule::BERNOULLI;
  EventId m_windowOn, m_windowOff;
  Time m_period;
  /// Offset of this producer's duty-cycle boundaries from time 0: it redraws its on/off
  /// state at m_phaseOffset + k * m_period. The model gives every producer an independent
  /// phase, drawn uniformly over the period; leaving this at 0 puts every producer in
  /// lockstep, which the model never does. Must match the phase handed to
  /// PrefaceStrategy::SetOracleInfo() for the same prefix, or the router's belief resets
  /// land mid-way through the producer's real on/off period.
  Time m_phaseOffset;
  double m_linkSuccessRate;
  /// "publication" (default): a reading is published at each period boundary, and the Data
  /// carries what is left of its life, FreshnessPeriod = Freshness - (now - period start), so
  /// every cached copy of it expires at publication + R_D (Eq. rtof). "episode": the full
  /// Freshness from whenever the Data is sent, the behaviour before 2026-10-28.
  std::string m_freshnessClock;
  Time m_freshnessCap;              ///< the configured Freshness (R_D), read at start-up
  bool m_on;
  Ptr<UniformRandomVariable> m_dutyRand;
  Ptr<UniformRandomVariable> m_linkRand;
  EventId m_toggleEvent;
};

} // namespace ndn
} // namespace ns3

#endif // NDN_PRODUCER_DUTY_CYCLE_H
