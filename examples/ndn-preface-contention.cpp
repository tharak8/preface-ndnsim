/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/**
 * ndn-preface-contention.cpp
 *
 * The same PreFACE scenario as examples/ndn-preface-simulation.cpp, but with the router and
 * all producers sharing a real IEEE 802.15.4 (lr-wpan) medium instead of dedicated
 * point-to-point links, so CSMA-CA contention, backoff and collisions are real physics rather
 * than assumed away. Consumers stay on point-to-point links behind the router: contention
 * belongs on the producer side, where the model's assumptions are at stake.
 *
 * Per-producer link quality (n_i) is still *imposed* via DutyCycleProducer's LinkSuccessRate
 * attribute (an independent Bernoulli drop layered on top of whatever the real channel already
 * did), identically to the point-to-point scenario's RateErrorModel -- so contention is the
 * only new physics versus examples/ndn-preface-simulation.cpp, not an emergent link quality.
 *
 * Deliberate extra simplification versus the point-to-point scenario: lr-wpan's NetDevice has a
 * hard, unraisable 114-byte MAC payload ceiling (no fragmentation -- LrWpanNetDevice::Send()
 * just drops anything bigger and logs "Fragmentation is needed"), so PayloadSize defaults much
 * smaller here than the point-to-point run's 1024 bytes. This is realistic for the constrained
 * devices 802.15.4 targets, not a workaround; it's called out here because it's a real
 * difference in what's being measured, not because it's a limitation to hide.
 *
 * Arms (--strategy): "preface" (PreFACE), "fresh" (same strategy, demand weight forced to 1),
 * "best-route" (stock NFD, no PreFACE code at all).
 *
 * Usage:
 *     ./waf --run="ndn-preface-contention --strategy=preface --nProducers=20"
 */

#include <cmath>

#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/point-to-point-module.h"
#include "ns3/mobility-module.h"
#include "ns3/lr-wpan-module.h"
#include "ns3/ndnSIM-module.h"

#include "ns3/ndnSIM/NFD/daemon/table/cs-policy-preface.hpp"
#include "ns3/ndnSIM/NFD/daemon/fw/preface-strategy.hpp"
#include "ns3/ndnSIM/utils/energy-tracer.hpp"

#include <algorithm>
#include <iomanip>
#include <map>
#include <utility>
#include <csignal>
#include <cstring>
#include <execinfo.h>
#include <unistd.h>
#include <cmath>
#include <string>
#include <vector>

namespace ns3 {

/// Print a native backtrace on abort, as ndn-preface-simulation.cpp does: an uncaught
/// exception raises SIGABRT and lldb needs interactive authorisation on macOS, so this is the
/// only way to see where a crash came from in a batch sweep.
static void
AbortBacktrace(int sig)
{
  void* frames[64];
  int n = ::backtrace(frames, 64);
  const char* msg = "\n=== fatal signal, backtrace ===\n";
  ssize_t ignored = ::write(STDERR_FILENO, msg, ::strlen(msg));
  (void)ignored;
  ::backtrace_symbols_fd(frames, n, STDERR_FILENO);
  ::signal(sig, SIG_DFL);
  ::raise(sig);
}

int
main(int argc, char* argv[])
{
  ::signal(SIGABRT, AbortBacktrace);
  ::signal(SIGSEGV, AbortBacktrace);

  // ---------------- Parameters (mirrors ndn-preface-simulation.cpp's) ----------------
  uint32_t nProducers = 20;
  uint32_t nConsumers = 75;
  double gamma = 0.1;
  double zipfS = 0.8;
  // T_D=400ms. (Originally 1.0s, which -- before PrefaceStrategy read oracle-true rho via
  // SetOracleInfo -- made the strategy's old EWMA-based demand estimate initialize to exactly
  // FRESH's forced constant at that specific period value, making the two arms coincide on
  // every name's first-ever probe. That estimator is gone now, replaced by oracle rho.)
  double periodSeconds = 0.4;
  // A discrete arrival slot, separate from the duty-cycle period, as in
  // ndn-preface-simulation.cpp. Before this existed the scenario ran one slot per period, so
  // T_D was a single slot: an episode was evaluated at most once, with almost no residual
  // freshness left when it was, and PrefaceStrategy abandoned every episode at every lambda
  // that did not crash (measured: episodes_gave_up == episodes_started, probes == 0). The
  // threshold rule needs T_D to be several slots for the belief and the residual to have room
  // to decay, which is what Prop. V.1 describes. 40 ms x 10 slots keeps the paper's T_D at
  // 0.4 s while leaving the 250 kbit/s lr-wpan channel able to carry the probe rate.
  uint32_t slotMs = 40;
  uint32_t cacheSize = 10;
  uint32_t probeBudget = 1;
  uint32_t radioCap = 1;       // transmissions/slot the router's one radio can make
  // Re-calibrated after the oracle-info gain-formula fix (SetOracleInfo/SetOracleRho -- the
  // extra n_i factor and the switch from EWMA-estimated to true rho both pull gain down for
  // the same lambda). lambda=0.1 (the prior value) now abandons enough requests to trigger a
  // separate, pre-existing NFD NameTree/FIB bug under heavy PIT churn -- reproducibly crashes
  // (`Assertion failed: (nte != nullptr), function erase, file pit.cpp`) at several seeds; not
  // reproducible with best-route (which almost never rejects, hence far less PIT churn) at the
  // same seeds. Root cause not fixed (would mean patching NFD's NameTree, out of scope here).
  // 0.02 avoids the crash (verified clean across --RngRun 1-5) but is *too* low: the threshold
  // never binds regardless of rho_c, so preface/fresh forward everything and come out
  // bit-identical -- the same symptom the period=1.0 bug caused, for an unrelated reason. 0.05
  // is calibrated to satisfy both: verified clean across --RngRun 1-5 *and* still discriminates
  // the two arms (some requests do get abandoned, and rho_c changes which ones). See
  // results/README.md.
  double lambda = 0.05;
  double dutyLow = 0.3, dutyHigh = 0.9;
  double linkLow = 0.5, linkHigh = 0.95;
  bool useCalu = false;
  bool popularityLinkCorr = false;
  double simSeconds = 120.0;
  std::string strategy = "preface";   // preface | fresh | best-route
  uint32_t payloadSize = 20;          // must clear lr-wpan's 114-byte MAC payload ceiling
  double areaRadius = 5.0;            // meters; keeps every producer within radio range of the
                                       // router so real contention, not range, gates delivery

  CommandLine cmd;
  cmd.AddValue("nProducers", "Number of producers (catalogue size N)", nProducers);
  cmd.AddValue("nConsumers", "Number of consumers C", nConsumers);
  cmd.AddValue("gamma", "Per-consumer per-slot request probability", gamma);
  cmd.AddValue("zipfS", "Zipf skew exponent s", zipfS);
  cmd.AddValue("period", "Content lifetime / duty-cycle period, in seconds (T_D)", periodSeconds);
  cmd.AddValue("slotMs", "Milliseconds per discrete arrival slot (T_D must be a multiple)", slotMs);
  cmd.AddValue("cacheSize", "Router Content Store capacity (C_H)", cacheSize);
  cmd.AddValue("probeBudget", "Probes/slot the router's single radio can afford", probeBudget);
  cmd.AddValue("radioCap", "Interests/slot the router's single radio can transmit to the "
               "producers; any further Interest waits for a later slot (0 = no gate)", radioCap);
  cmd.AddValue("lambda", "Lagrange shadow price for the forwarding threshold", lambda);
  cmd.AddValue("dutyLow", "Lower bound of producer duty-cycle probability D_TRUE", dutyLow);
  cmd.AddValue("dutyHigh", "Upper bound of producer duty-cycle probability D_TRUE", dutyHigh);
  cmd.AddValue("linkLow", "Lower bound of imposed per-producer link success probability", linkLow);
  cmd.AddValue("linkHigh", "Upper bound of imposed per-producer link success probability", linkHigh);
  cmd.AddValue("useCalu", "Weight cache utility by 1/N_LINK (CALU) instead of plain LU", useCalu);
  cmd.AddValue("popularityLinkCorr",
              "Force popular content (low producer index) onto the worst links", popularityLinkCorr);
  cmd.AddValue("simSeconds", "Simulation horizon, in seconds", simSeconds);
  cmd.AddValue("strategy", "Forwarding arm: preface | fresh | best-route", strategy);
  std::string freshnessClock = "publication";
  cmd.AddValue("freshnessClock", "Where residual freshness counts from: \"publication\", the "
               "producer's period start (Eq. rtof), or \"episode\", the request that opened "
               "the episode (the behaviour before 2026-10-28)", freshnessClock);
  cmd.AddValue("payloadSize", "Producer Data payload size, in bytes (lr-wpan MTU is 114)",
              payloadSize);
  cmd.AddValue("areaRadius", "Radius (m) producers are scattered within around the router",
              areaRadius);
  cmd.Parse(argc, argv);
  if (freshnessClock != "publication" && freshnessClock != "episode") {
    NS_FATAL_ERROR("--freshnessClock must be publication or episode, got: " << freshnessClock);
  }
  const bool publicationClock = freshnessClock == "publication";

  Config::SetDefault("ns3::PointToPointNetDevice::DataRate", StringValue("10Mbps"));
  Config::SetDefault("ns3::PointToPointChannel::Delay", StringValue("2ms"));

  Time period = Seconds(periodSeconds);
  Time slotTime = MilliSeconds(slotMs);

  // ---------------- Topology ----------------
  //     producer_1 .. producer_N --\  (shared 802.15.4 PAN)     /-- consumer_1 .. consumer_C
  //                                  >------------ router ------<        (point-to-point)
  NodeContainer routerContainer;
  routerContainer.Create(1);
  Ptr<Node> router = routerContainer.Get(0);

  NodeContainer producers;
  producers.Create(nProducers);
  NodeContainer consumers;
  consumers.Create(nConsumers);

  NodeContainer wirelessNodes; // router + producers, in that order (router is index 0)
  wirelessNodes.Add(router);
  wirelessNodes.Add(producers);

  // ---------------- Shared 802.15.4 medium (router + all producers, one PAN) ----------------
  Ptr<UniformRandomVariable> rho = CreateObject<UniformRandomVariable>();
  rho->SetAttribute("Min", DoubleValue(0.0));
  rho->SetAttribute("Max", DoubleValue(areaRadius));

  MobilityHelper mobility;
  mobility.SetPositionAllocator("ns3::RandomDiscPositionAllocator", "X", DoubleValue(0.0),
                                "Y", DoubleValue(0.0), "Rho", PointerValue(rho));
  mobility.SetMobilityModel("ns3::ConstantPositionMobilityModel");
  mobility.Install(wirelessNodes);
  router->GetObject<MobilityModel>()->SetPosition(Vector(0, 0, 0)); // router at the center

  LrWpanHelper lrWpanHelper;
  NetDeviceContainer wirelessDevices = lrWpanHelper.Install(wirelessNodes);
  lrWpanHelper.AssociateToPan(wirelessDevices, 0xCAFE);
  for (uint32_t i = 0; i < wirelessNodes.GetN(); i++) {
    Ptr<LrWpanNetDevice> dev = DynamicCast<LrWpanNetDevice>(wirelessDevices.Get(i));
    lrWpanHelper.AddMobility(dev->GetPhy(), wirelessNodes.Get(i)->GetObject<MobilityModel>());
  }

  PointToPointHelper p2p;
  for (uint32_t c = 0; c < nConsumers; c++) {
    p2p.Install(router, consumers.Get(c));
  }

  // ---------------- Per-producer world parameters (imposed, identical to the p2p scenario) ---
  Ptr<UniformRandomVariable> worldRand = CreateObject<UniformRandomVariable>();
  worldRand->SetStream(1);

  // The content-name root stays "/pacer" although the scheme is now PreFACE. It is part of every
  // Interest and Data name on the wire, so renaming it adds two bytes to each packet: that shifts
  // transmission times on the point-to-point links and, on the 127-byte 802.15.4 frames of the
  // contention scenario, changes results outright. Keeping it lets this binary reproduce the
  // recorded campaigns byte for byte. It is a wire-format constant, not the scheme's name.
  const ndn::Name rootPrefix("/pacer");
  std::vector<ndn::Name> producerNames(nProducers + 1); // 1-based, matching GetNextSeq()'s [1, N]
  std::vector<double> dutyCycles(nProducers + 1);
  std::vector<double> linkSuccessRates(nProducers + 1);

  // Oracle popularity: p_c[i] = i^-S / sum(k^-S),
  // RHO[i] = C * GAMMA * p_pop[i]. Now that the scenario has a discrete slot, this is a
  // literal port: gamma is the per-slot request probability and rho is per slot, which is the
  // unit SetOracleInfo() documents and the unit the paper's lambda is calibrated in. The
  // earlier per-second form inflated the demand term by 1/slotSeconds.
  double zipfSum = 0.0;
  for (uint32_t i = 1; i <= nProducers; i++) {
    zipfSum += std::pow(static_cast<double>(i), -zipfS);
  }
  double slotDemandRate = nConsumers * gamma;   // per slot: C * gamma

  for (uint32_t i = 1; i <= nProducers; i++) {
    dutyCycles[i] = worldRand->GetValue(dutyLow, dutyHigh);
    if (popularityLinkCorr) {
      double frac = nProducers > 1 ? static_cast<double>(i - 1) / (nProducers - 1) : 0.0;
      linkSuccessRates[i] = linkLow + frac * (linkHigh - linkLow);
    }
    else {
      linkSuccessRates[i] = worldRand->GetValue(linkLow, linkHigh);
    }

    ndn::Name contentName(rootPrefix);
    contentName.appendSequenceNumber(i);
    producerNames[i] = contentName;

    if (useCalu) {
      nfd::cs::PrefaceLuPolicy::SetLinkWeight(contentName, 1.0 / linkSuccessRates[i]);
    }

    // The oracle-information variants are handed the producer's true duty cycle, link
    // quality and demand rate directly, not estimates of them -- see
    // PrefaceStrategy::SetOracleInfo()'s comment for why.
    double pPop = std::pow(static_cast<double>(i), -zipfS) / zipfSum;
    double rho = slotDemandRate * pPop;
    nfd::fw::PrefaceStrategy::SetOracleInfo(contentName, dutyCycles[i], linkSuccessRates[i], rho);
    nfd::cs::PrefaceLuPolicy::SetOracleRho(contentName, rho);
  }

  // ---------------- NDN stack ---------------- (see ndn-preface-simulation.cpp's comment on
  // why leaf/router StackHelpers must be two separate instances)
  ndn::StackHelper leafHelper;
  leafHelper.setCsSize(0);
  leafHelper.Install(producers);
  leafHelper.Install(consumers);

  ndn::StackHelper routerHelper;
  routerHelper.setPolicy("nfd::cs::preface-lu");
  routerHelper.setCsSize(cacheSize);
  routerHelper.Install(router);

  ndn::Name strategyName;
  if (strategy == "best-route") {
    strategyName = ndn::Name("/localhost/nfd/strategy/best-route");
  }
  else {
    // "preface" and "fresh" are the same registered strategy; FRESH just sets
    // demand-weighted~false (Remark 4's reduction -- see preface-strategy.hpp).
    strategyName = ndn::Name("/localhost/nfd/strategy/preface");
    strategyName.appendVersion(1);
    strategyName.append("probe-budget~" + std::to_string(probeBudget));
    strategyName.append("lambda~" + std::to_string(lambda));
    strategyName.append("slot-duration~" + std::to_string(slotMs));
    // Without period~ the strategy sets T_D = one slot (see PrefaceStrategy's parse), which
    // is the degenerate case this scenario used to run in.
    strategyName.append("period~"
                        + std::to_string(static_cast<int64_t>(period.GetMilliSeconds())));
    strategyName.append(std::string("demand-weighted~") + (strategy == "fresh" ? "0" : "1"));
    strategyName.append("clock~" + freshnessClock);
  }
  // Router only, as ndn-preface-simulation.cpp does. InstallAll() put PrefaceStrategy on the
  // producers too, where the only nexthop for a name is that node's own local app face: the
  // strategy then called sendProbe() on it, and AppLinkService::doSendInterest() does
  // interest.shared_from_this() on the stack-allocated probe Interest, which throws
  // bad_weak_ptr. That is why every lambda low enough to actually probe used to abort here
  // (and why the only lambda that "worked" was one so high that nothing was ever probed).
  // Producers keep NFD's default strategy; they are endpoints and forward nothing.
  ndn::StrategyChoiceHelper::Install(router, rootPrefix, strategyName);

  // ---------------- Global routing ----------------
  ndn::GlobalRoutingHelper globalRouting;
  globalRouting.InstallAll();
  for (uint32_t i = 1; i <= nProducers; i++) {
    globalRouting.AddOrigin(producerNames[i].toUri(), producers.Get(i - 1));
  }

  // ---------------- Producers: one content each, duty-cycled, imposed link loss ----------------
  for (uint32_t i = 1; i <= nProducers; i++) {
    ndn::AppHelper producerHelper("ns3::ndn::DutyCycleProducer");
    producerHelper.SetPrefix(producerNames[i].toUri());
    producerHelper.SetAttribute("PayloadSize", StringValue(std::to_string(payloadSize)));
    producerHelper.SetAttribute("Freshness", TimeValue(period));
    producerHelper.SetAttribute("FreshnessClock", StringValue(freshnessClock));
    producerHelper.SetAttribute("DutyCycle", DoubleValue(dutyCycles[i]));
    producerHelper.SetAttribute("Period", TimeValue(period));
    producerHelper.SetAttribute("LinkSuccessRate", DoubleValue(linkSuccessRates[i]));
    producerHelper.Install(producers.Get(i - 1));
  }

  // ---------------- Consumers: Zipf-popular, slotted-Bernoulli demand ----------------
  ndn::AppHelper consumerHelper("ns3::ndn::ConsumerZipfBernoulli");
  consumerHelper.SetPrefix(rootPrefix.toUri());
  consumerHelper.SetAttribute("NumberOfContents", StringValue(std::to_string(nProducers)));
  consumerHelper.SetAttribute("q", StringValue("0"));
  consumerHelper.SetAttribute("s", StringValue(std::to_string(zipfS)));
  consumerHelper.SetAttribute("SlotDuration", TimeValue(slotTime));
  consumerHelper.SetAttribute("SlotProbability", DoubleValue(gamma));
  consumerHelper.Install(consumers);

  ndn::GlobalRoutingHelper::CalculateRoutes();


  // ---------------- Derived slot constants (the lifted accounting speaks in slots) --------
  // Same definitions as ndn-preface-simulation.cpp: one arrival slot is slotMs, T_D is
  // periodSeconds, and a delivered copy is credited residual freshness against T_D in slots.
  // The slot is coarser than the point-to-point scenario's 10 ms because the shared 802.15.4
  // channel cannot carry probeBudget probes every 10 ms; the question this scenario answers
  // is whether the ordering survives a contended medium, not what the levels are at the
  // point-to-point nominal point.
  const Time slot = slotTime;
  const double residualCap = periodSeconds / slotTime.GetSeconds();   // T_D in slots
  const uint64_t nSlots = static_cast<uint64_t>(simSeconds / slotTime.GetSeconds());
  const std::string probeCountFile = "";

  // ---------------- Instrumentation ------------------------------------------------------
  std::map<ndn::Name, uint32_t> probeCounts;
  uint64_t totalProbes = 0, totalProbeSuccesses = 0;
  uint64_t csHits = 0, csMisses = 0;
  uint64_t servedByFetch = 0;                       // sum of waiting_c over fetched episodes
  uint64_t episodesStarted = 0, episodesFetched = 0, episodesGaveUp = 0, episodesExpired = 0;
  double delayWeightedSlots = 0.0;                  // request-weighted delay accumulator
  // Per-episode (delay, requests-served) pairs, kept so the SUMMARY can report the delay
  // *distribution* and not only its mean. A mean of 83 slots is compatible with tails an
  // age-sensitive consumer can and cannot use, so the percentiles are the quantity that
  // settles the comparison against a retransmitting strategy. Weighted by the requests each
  // fetch serves, exactly as the mean is: the percentile is over served requests, not over
  // episodes, so a fetch that serves a large PIT batch counts once per request behind it.
  std::vector<std::pair<double, uint64_t>> delaySamples;         // preface accounting
  std::vector<std::pair<double, uint64_t>> delaySamplesGeneric;  // strategy-independent
  // J: freshness-weighted service. Every served request is credited the
  // residual freshness of the copy that served it, on the R_D scale, so a hit and a fresh
  // fetch are worth the same for the same residual. J/issued is the paper's RToF.
  double jHits = 0.0;          // credit from Content Store hits (shared by both accountings)
  double jFetchStrategy = 0.0;  // credit from PrefaceStrategy's own episode signals
  double jFetchGeneric = 0.0;   // credit from the strategy-independent accounting below
  std::map<ndn::Name, Time> cacheBorn;              // where each cached copy's clock starts
  // Every producer here shares phase 0, so under the publication clock a delivery's freshness
  // counts from the last boundary k * T_D (Eq. rtof); under the episode clock, from fallback.
  auto periodIndex = [&, period]() -> int64_t {
    return static_cast<int64_t>(std::floor(Simulator::Now().GetDouble() / period.GetDouble()));
  };
  auto clockOrigin = [&, period](Time fallback) {
    if (!publicationClock) {
      return fallback;
    }
    return period * periodIndex();
  };

  // Strategy-independent episode accounting, driven only by forwarder signals. The stock NFD
  // strategies have no probe or episode concept and emit none of PrefaceStrategy's signals, so
  // without this there is nothing to compare them on. It reconstructs the same definitions
  // from CS hit/miss and satisfaction alone: an episode opens on the first miss for a name,
  // every further miss aggregates behind it, and a Data that satisfies the PIT entry serves all
  // of them. For the preface arm both accountings run and must agree -- see the SUMMARY line's
  // served_generic, which exists to be diffed against served.
  struct GenEpisode
  {
    Time start{0};
    uint64_t waiting = 0;
    bool active = false;
    // Publication clock: only requests that arrived in the delivery's own period are within
    // their deadline (R_D = T_D); see ndn-preface-simulation.cpp.
    int64_t lastPeriod = 0;
    uint64_t inLastPeriod = 0;
  };
  std::map<ndn::Name, GenEpisode> genEpisodes;
  uint64_t servedGeneric = 0;
  double delayWeightedGeneric = 0.0;   // request-weighted delay, generic path
  {
    Ptr<ndn::L3Protocol> routerL3 = router->GetObject<ndn::L3Protocol>();
    auto forwarder = routerL3->getForwarder();

    // The system model's minislot: the router's one radio makes at most radioCap
    // transmissions toward the producers per slot, whatever strategy is choosing them.
    forwarder->setUpstreamSlotCap(radioCap, ::ndn::time::nanoseconds(slot.GetNanoSeconds()));

    // Every arrival is either a cache hit or goes on to the
    // episode machinery. hits + misses is exactly state.issued.
    forwarder->afterCsHit.connect(
      [&, slot, residualCap](const ndn::Interest& interest, const ndn::Data& data) {
        ++csHits;
        // J += n_arr * residual(cacheBorn[c], t). The producer answers with the
        // Interest's own name, so the Data name is the content name cacheBorn is keyed by.
        auto born = cacheBorn.find(data.getName());
        double ageSlots = born == cacheBorn.end()
          ? 0.0
          : (Simulator::Now() - born->second).GetSeconds() / slot.GetSeconds();
        jHits += std::max(0.0, residualCap - ageSlots);
      });
    forwarder->afterCsMiss.connect([&](const ndn::Interest& interest) {
      ++csMisses;
      if (!rootPrefix.isPrefixOf(interest.getName())) {
        return;   // NFD management traffic, not content -- see the note on `issued` below
      }
      GenEpisode& e = genEpisodes[interest.getName()];
      if (!e.active) {
        e.active = true;
        e.start = Simulator::Now();
        e.waiting = 0;
        e.inLastPeriod = 0;
      }
      ++e.waiting;
      if (periodIndex() != e.lastPeriod) {
        e.lastPeriod = periodIndex();
        e.inLastPeriod = 0;
      }
      ++e.inLastPeriod;
    });

    // A Data that satisfies the PIT entry serves every request aggregated behind it. The CS
    // face is excluded because a store hit is already counted by afterCsHit, and crediting it
    // here as well would double-count it.
    forwarder->beforeSatisfyInterest.connect(
      [&, slot, residualCap](const nfd::pit::Entry&, const nfd::Face& inFace,
                             const ndn::Data& data) {
        if (inFace.getId() == nfd::face::FACEID_CONTENT_STORE
            || !rootPrefix.isPrefixOf(data.getName())) {
          return;
        }
        auto it = genEpisodes.find(data.getName());
        if (it == genEpisodes.end() || !it->second.active) {
          return;
        }
        double ageSlots = (Simulator::Now() - it->second.start).GetSeconds() / slot.GetSeconds();
        servedGeneric += it->second.waiting;
        delayWeightedGeneric += static_cast<double>(it->second.waiting) * ageSlots;
        if (it->second.waiting > 0) {
          delaySamplesGeneric.emplace_back(ageSlots, it->second.waiting);
        }
        double freshAgeSlots = (Simulator::Now() - clockOrigin(it->second.start)).GetSeconds()
                               / slot.GetSeconds();
        uint64_t creditable = it->second.waiting;
        if (publicationClock) {
          creditable = it->second.lastPeriod == periodIndex() ? it->second.inLastPeriod : 0;
        }
        jFetchGeneric += static_cast<double>(creditable)
                         * std::max(0.0, residualCap - freshAgeSlots);
        cacheBorn[data.getName()] = clockOrigin(Simulator::Now());
        it->second.active = false;
      });

    // An expiring PIT entry is an episode that was never served: drop it so a later Data for
    // the same name opens a fresh episode instead of inheriting this one's backlog.
    forwarder->beforeExpirePendingInterest.connect([&](const nfd::pit::Entry& entry) {
      auto it = genEpisodes.find(entry.getName());
      if (it != genEpisodes.end()) {
        it->second.active = false;
      }
    });

    nfd::fw::Strategy& active = forwarder->getStrategyChoice().findEffectiveStrategy(rootPrefix);
    auto* preface = dynamic_cast<nfd::fw::PrefaceStrategy*>(&active);
    if (strategy == "best-route") {
      // A stock NFD strategy: none of PrefaceStrategy's signals exist, and the generic
      // accounting above is the only source of served/J for this arm.
      if (preface != nullptr) {
        std::cerr << "FATAL: --strategy=best-route but PrefaceStrategy is active"
                  << std::endl;
        return 1;
      }
    }
    else {
      // Deliberately not NS_ASSERT: an optimized build compiles those out, and this is the one
      // failure that is otherwise silent -- if the strategy name does not parse, NFD falls back
      // to best-route and the run produces plausible-looking numbers for the wrong strategy.
      if (preface == nullptr) {
      std::cerr << "FATAL: PrefaceStrategy is not the effective strategy on " << rootPrefix
                << " (got " << active.getInstanceName() << ")" << std::endl;
      return 1;
    }

    preface->afterProbeSent.connect([&probeCounts, &totalProbes](const ndn::Name& name) {
      probeCounts[name]++;
      totalProbes++;
    });
    preface->afterProbeOutcome.connect(
      [&totalProbeSuccesses](const ndn::Name&, bool answered) {
        if (answered) {
          totalProbeSuccesses++;
        }
      });
    preface->afterEpisodeEnded.connect(
      [&](const ndn::Name& name, uint64_t waiting, nfd::fw::PrefaceStrategy::EpisodeEnd why,
          double ageSlots, double freshAgeSlots) {
        ++episodesStarted;
        switch (why) {
        case nfd::fw::PrefaceStrategy::EpisodeEnd::FETCHED:
          ++episodesFetched;
          servedByFetch += waiting;
          delayWeightedSlots += static_cast<double>(waiting) * ageSlots;
          if (waiting > 0) {
            delaySamples.emplace_back(ageSlots, waiting);
          }
          // J += waiting_c * residual(episodeStart, t) -- credited from when
          // the episode opened, not from the fetch, so a slow fetch is worth less. The fetched
          // copy is what _admit_to_cache() stores, so this is also cache_born[c] = t.
          jFetchStrategy += static_cast<double>(waiting)
                            * std::max(0.0, residualCap - freshAgeSlots);
          cacheBorn[name] = clockOrigin(Simulator::Now());
          break;
        case nfd::fw::PrefaceStrategy::EpisodeEnd::GAVE_UP:
          ++episodesGaveUp;
          break;
        case nfd::fw::PrefaceStrategy::EpisodeEnd::EXPIRED:
          ++episodesExpired;
          break;
        }
      });
    }
  }


  // ---------------- Energy: router + every producer's lr-wpan radio ----------------
  auto energyTracers = ndn::EnergyTracer::InstallAll(wirelessNodes, "energy-trace.txt");
  if (strategy != "best-route") {
    Ptr<ndn::L3Protocol> routerL3 = router->GetObject<ndn::L3Protocol>();
    nfd::fw::Strategy& active =
      routerL3->getForwarder()->getStrategyChoice().findEffectiveStrategy(rootPrefix);
    auto* preface = dynamic_cast<nfd::fw::PrefaceStrategy*>(&active);
    NS_ASSERT_MSG(preface != nullptr, "expected PrefaceStrategy to be active on " << rootPrefix);
    energyTracers[0]->ConnectStrategy(*preface); // index 0: router, per wirelessNodes' order
  }

  Simulator::Stop(Seconds(simSeconds));

  Simulator::Run();

  // Weighted percentile over served requests: sort episodes by delay, walk the cumulative
  // request weight, and return the delay of the episode in which the cumulative weight first
  // reaches q of the total. Ties and the empty case return NaN rather than a misleading 0.
  auto delayPercentile = [](std::vector<std::pair<double, uint64_t>> v, double q) -> double {
    if (v.empty()) {
      return std::nan("");
    }
    std::sort(v.begin(), v.end(),
              [](const auto& a, const auto& b) { return a.first < b.first; });
    long double total = 0.0L;
    for (const auto& s : v) {
      total += static_cast<long double>(s.second);
    }
    const long double target = q * total;
    long double cum = 0.0L;
    for (const auto& s : v) {
      cum += static_cast<long double>(s.second);
      if (cum >= target) {
        return s.first;
      }
    }
    return v.back().first;
  };

  // ---------------- Summary -----------------------------------------------------------
  // Interests the router actually put on the wire, read off its own face counters. This is
  // the energy measure for every arm: PrefaceStrategy counts its probes itself, but the stock
  // strategies have no such notion, and a counter that is maintained by NFD rather than by
  // this port is the one number both can be compared on. For the preface arm it is also a
  // check on the strategy's own counter -- see probes vs probes_out on the SUMMARY line.
  uint64_t probesOut = 0;
  {
    Ptr<ndn::L3Protocol> routerL3 = router->GetObject<ndn::L3Protocol>();
    for (const auto& face : routerL3->getFaceTable()) {
      // Non-local faces only. The router also has a local-scope internal face, over which
      // ndnSIM's helpers issue NFD management commands (strategy-choice/set, FIB inserts) at
      // startup; those are Interests too, and counting them would put a fixed offset -- 305 of
      // them in the 50-producer/200-consumer topology -- into the energy figure. Measured
      // directly by running with a lambda so large that the strategy probes nothing: the
      // counter still read 305.
      if (face.getScope() == ::ndn::nfd::FACE_SCOPE_NON_LOCAL) {
        probesOut += face.getCounters().nOutInterests;
      }
    }
  }

  // NOTE: `issued` counts every Content Store lookup, including the ~100 NFD management
  // Interests the helpers issue at startup, so it sits a fixed ~100 above the C*gamma*T_SLOTS
  // the model expects (0.05% at paper scale, 2% at 500 slots). It is deliberately left
  // unfiltered: every arm and every configuration carries the identical offset, so it cancels
  // in every comparison, and filtering it now would make new runs incomparable with the
  // completed sweeps for no measurable gain. The episode accounting above *is* filtered,
  // because there the contamination is not a rounding error but the whole signal.
  // "fresh" is the same PrefaceStrategy with the demand weight forced to 1,
  // so it emits the episode signals too; only best-route needs the generic path.
  const bool isPreface = (strategy != "best-route");
  uint64_t issued = csHits + csMisses;
  uint64_t served = csHits + (isPreface ? servedByFetch : servedGeneric);
  double J = jHits + (isPreface ? jFetchStrategy : jFetchGeneric);
  uint64_t energyProbes = isPreface ? totalProbes : probesOut;
  double sat = issued ? static_cast<double>(served) / issued : std::nan("");
  double hr = issued ? static_cast<double>(csHits) / issued : std::nan("");
  // Weighted by the requests each fetch serves. The generic path has to
  // carry its own accumulator: PrefaceStrategy's episode signal is where the other one comes
  // from, and a stock NFD strategy emits nothing. Reporting the unpopulated field would have
  // shown every baseline serving in exactly 0.00 slots, which is not a measurement.
  double meanDelay = served
    ? (isPreface ? delayWeightedSlots : delayWeightedGeneric) / served
    : std::nan("");
  // C_ENERGY = 1.0 is the only value implemented, so energy spent == probes issued.
  double energySpent = static_cast<double>(energyProbes);
  double rtof = issued ? J / issued : std::nan("");

  std::cout << std::setprecision(10);
  std::cout << "PROBE_TOTALS probes=" << totalProbes << " successes=" << totalProbeSuccesses
            << std::endl;
  std::cout << "SUMMARY"
            << " issued=" << issued
            << " served=" << served
            << " hits=" << csHits
            << " SAT=" << sat
            << " HR=" << hr
            << " mean_delay_slots=" << meanDelay
            << " p50_delay_slots=" << delayPercentile(isPreface ? delaySamples : delaySamplesGeneric, 0.50)
            << " p95_delay_slots=" << delayPercentile(isPreface ? delaySamples : delaySamplesGeneric, 0.95)
            << " p99_delay_slots=" << delayPercentile(isPreface ? delaySamples : delaySamplesGeneric, 0.99)
            << " probes=" << totalProbes
            << " probe_successes=" << totalProbeSuccesses
            << " mean_energy_per_slot=" << (nSlots ? static_cast<double>(energyProbes) / nSlots : 0.0)
            << " episodes_started=" << episodesStarted
            << " episodes_fetched=" << episodesFetched
            << " episodes_gave_up=" << episodesGaveUp
            << " episodes_expired=" << episodesExpired
            << " J=" << J
            << " RToF=" << rtof
            << " J_norm=" << rtof
            << " energy_spent=" << energySpent
            << " probes_out=" << probesOut
            << " served_generic=" << (csHits + servedGeneric)
            << " J_generic=" << (jHits + jFetchGeneric)
            << " pit_detached_erases=" << nfd::pit::Pit::getDetachedErases()
            << " strategy=" << strategy
            << " cache_policy=" << (useCalu ? "calu" : "lu")
            << std::endl;


  Simulator::Destroy();

  return 0;
}

} // namespace ns3

int
main(int argc, char* argv[])
{
  return ns3::main(argc, argv);
}
