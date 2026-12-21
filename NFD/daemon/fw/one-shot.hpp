/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil -*- */
/**
 * \file one-shot.hpp
 * \brief "One probe, then done" mode for the stock NFD baselines (BestRoute, Multicast, ASF).
 *
 * Stock NFD strategies re-forward a pending Interest whenever a later Interest for the same
 * name arrives outside the exponential retransmission-suppression window (10 ms .. 250 ms).
 * In the PreFACE scenario every later consumer request is such a "retransmission", so the
 * stock strategies keep probing a pending item and serve it long after its period ends.
 *
 * With one-shot enabled, a strategy forwards an Interest once, when its PIT entry is created,
 * and never again; later requests aggregate on the entry. The entry is pinned to expire at
 * the end of its producer's duty-cycle period (phase + k * T_D), so the next period's first
 * request opens a fresh entry and probes once more. This mirrors the system model, in which a
 * request is abandoned at its period's end.
 *
 * The scenario enables the mode and registers each producer's period phase; the strategies
 * read it. Disabled by default, so every strategy behaves exactly as shipped unless asked.
 */

#ifndef NFD_DAEMON_FW_ONE_SHOT_HPP
#define NFD_DAEMON_FW_ONE_SHOT_HPP

#include "table/pit-entry.hpp"

#include <map>

namespace nfd {
namespace fw {
namespace one_shot {

struct Config
{
  bool enabled = false;
  time::nanoseconds period{0};                 ///< T_D
  std::map<Name, time::nanoseconds> phase;     ///< producer prefix -> period boundary offset
};

inline Config&
config()
{
  static Config c;
  return c;
}

/// Turn the mode on for every NFD baseline strategy, with duty-cycle period \p period.
inline void
Enable(time::nanoseconds period)
{
  config().enabled = true;
  config().period = period;
}

/// Register the period boundary offset of the producer serving \p prefix.
inline void
SetPhase(const Name& prefix, time::nanoseconds phase)
{
  config().phase[prefix] = phase;
}

inline bool
enabled()
{
  return config().enabled && config().period.count() > 0;
}

/// Time left until the current period of the producer serving \p name ends (at least 1 ms).
inline time::milliseconds
untilPeriodEnd(const Name& name)
{
  const Config& c = config();
  time::nanoseconds phase{0};
  for (size_t len = name.size() + 1; len-- > 0;) {
    auto it = c.phase.find(name.getPrefix(len));
    if (it != c.phase.end()) {
      phase = it->second;
      break;
    }
  }
  auto now = time::duration_cast<time::nanoseconds>(time::steady_clock::now().time_since_epoch());
  int64_t p = c.period.count();
  int64_t x = (now - phase).count();
  int64_t k = x >= 0 ? x / p : -((-x + p - 1) / p);
  time::nanoseconds end = phase + time::nanoseconds((k + 1) * p);
  auto left = time::duration_cast<time::milliseconds>(end - now);
  return left.count() < 1 ? time::milliseconds(1) : left;
}

/// True once the entry has been forwarded: in one-shot mode it is never forwarded again.
inline bool
alreadyForwarded(const pit::Entry& pitEntry)
{
  return !pitEntry.getOutRecords().empty();
}

} // namespace one_shot
} // namespace fw
} // namespace nfd

#endif // NFD_DAEMON_FW_ONE_SHOT_HPP
