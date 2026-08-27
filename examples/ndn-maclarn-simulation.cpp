/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/**
 * ndn-maclarn-simulation.cpp
 *
 * ndnSIM port of the MACLaRN energy-constrained retrieval model. The actual, authoritative
 * reference is python_code/2026_Forwarding/pacer/engine.py (forwarding_suite() in
 * pacer/config.py for this scenario's default parameters), not the older
 * python_code/MACLaRN_forwarding.ipynb/python_code/sim.py draft this file originally ported --
 * see MaclarnStrategy's header comment. N single-content producers with independent duty-cycle
 * on/off behavior and lossy links, C Zipf-popular consumers issuing slotted-Bernoulli Interest
 * traffic, a MACLaRN forwarding strategy (demand-weighted, energy-budgeted threshold probing) at
 * the router, and a Content Store replacement policy at the router -- plain LRU by default
 * (--cachePolicy=lru, matching forwarding_suite()'s RETENTION default so the forwarding-strategy
 * comparison isn't confounded by a smarter cache), or MaclarnLuPolicy's popularity x
 * residual-freshness rule, optionally channel-aware (--cachePolicy=lu|calu, Eq. 12/18).
 *
 * Topology: a single star -- one router, N producer leaves, C consumer leaves.
 *
 *     producer_1 .. producer_N --\                          /-- consumer_1 .. consumer_C
 *                                  >------------ router ----<
 *
 * Slot/period mapping to pacer/engine.py's discrete-time model (see MaclarnStrategy::hpp's
 * m_slotInterval/m_dutyPeriod split): world.py's arrivals ~ Binomial(C, GAMMA*p_pop) fire once
 * per *slot*; T_D is the duty-cycle/freshness period, expressed as a slot *count* (--tdSlots).
 * One slot = --slotMs milliseconds of simulated time here (default 10ms, the round-trip-time
 * scale used elsewhere in this codebase's ndnSIM port); --tdSlots * --slotMs is therefore T_D in
 * real time, and --nSlots * --slotMs is the simulated horizon (matching T_SLOTS).
 * ConsumerZipfBernoulli's SlotDuration is set to the slot (not the duty-cycle period) so the
 * arrival process's time resolution matches world.py's, independently of T_D.
 *
 * Oracle info: as in examples/ndn-maclarn-contention.cpp, this scenario calls
 * MaclarnStrategy::SetOracleInfo()/MaclarnLuPolicy::SetOracleRho() with the true D_TRUE[c],
 * N_LINK[c], RHO[c] this file draws for each producer -- pacer/engine.py's ORACLE/FRESH policies
 * are handed these directly, not estimates of them (run_simulation's info=="oracle" branch); see
 * MaclarnStrategy::SetOracleInfo()'s comment for why. --oracleInfo=false switches this off (the
 * strategy falls back to its own flat globals/EWMA-shaped guess) to reproduce this file's
 * original, pre-fix behavior for comparison.
 *
 * Usage (a few of forwarding_suite()'s parameters, see CommandLine::Parse for the rest):
 *
 *     ./waf --run="ndn-maclarn-simulation --nProducers=50 --nConsumers=200 --gamma=0.05"
 */

#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/point-to-point-module.h"
#include "ns3/ndnSIM-module.h"

#include "ns3/ndnSIM/NFD/daemon/table/cs-policy-maclarn.hpp"
#include "ns3/ndnSIM/NFD/daemon/fw/maclarn-strategy.hpp"
#include "ns3/ndnSIM/model/ndn-l3-protocol.hpp"

#include <cmath>
#include <fstream>
#include <map>
#include <string>
#include <vector>

namespace ns3 {

int
main(int argc, char* argv[])
{
  // ---------------- Parameters (forwarding_suite() defaults: N=50, C=200, gamma=0.05, s=0.8,
  // T_D=40 slots, C_ENERGY=1.0, B=5.0 -> probeBudget=5, C_H=10, T_SLOTS=20000) ----------------
  uint32_t nProducers = 50;    // N: catalogue size = number of producers (Assumption 1)
  uint32_t nConsumers = 200;   // C: consumers
  double gamma = 0.05;         // per-consumer per-slot request probability
  double zipfS = 0.8;          // Zipf skew exponent
  uint32_t slotMs = 10;        // milliseconds per discrete slot (world.py's arrival tick)
  uint32_t tdSlots = 40;       // T_D: content lifetime AND duty-cycle period length, in slots
  uint32_t nSlots = 20000;     // T_SLOTS: simulated horizon, in slots
  uint32_t cacheSize = 10;     // C_H: router cache capacity
  uint32_t probeBudget = 5;    // B/C_ENERGY: probes/slot the single radio can afford
  double lambda = 2.0;         // LAM: Lagrange shadow price
  double dutyLow = 0.3, dutyHigh = 0.9;     // D_TRUE range
  double linkLow = 0.5, linkHigh = 0.95;    // N_LINK range
  std::string cachePolicy = "lru"; // "lru" (nfd::cs::lru -- pacer/config.py's forwarding_suite()
                                    // RETENTION default; see its comment: "every number in
                                    // results_learning_v2/ was produced under LRU, NOT under the
                                    // paper's U_c rule") | "lu" (Eq. 12, MaclarnLuPolicy) |
                                    // "calu" (Eq. 18, MaclarnLuPolicy + 1/N_LINK weight)
  bool popularityLinkCorr = false; // force popularity/link-quality anti-correlation (Remark 4:
                                    // "popular = lossy") instead of independent random draws
  bool oracleInfo = true;      // wire SetOracleInfo()/SetOracleRho() (see file header comment)
  bool demandWeighted = true;  // false = FRESH (Remark 4's s=0 reduction)
  uint32_t rngRun = 1;         // ns-3 RngRun (independent seed across sweep points)
  std::string probeCountFile; // if non-empty, dump per-producer probe counts here at the end
                               // (M_c in the paper's notation -- fig:mcrank), one "<seq> <count>"
                               // line per producer, 1-indexed to match GetNextSeq()/popularity rank

  CommandLine cmd;
  cmd.AddValue("nProducers", "Number of producers (catalogue size N)", nProducers);
  cmd.AddValue("nConsumers", "Number of consumers C", nConsumers);
  cmd.AddValue("gamma", "Per-consumer per-slot request probability", gamma);
  cmd.AddValue("zipfS", "Zipf skew exponent s", zipfS);
  cmd.AddValue("slotMs", "Milliseconds per discrete slot (world.py's arrival tick)", slotMs);
  cmd.AddValue("tdSlots", "Content lifetime / duty-cycle period, in slots (T_D)", tdSlots);
  cmd.AddValue("nSlots", "Simulated horizon, in slots (T_SLOTS)", nSlots);
  cmd.AddValue("cacheSize", "Router Content Store capacity (C_H)", cacheSize);
  cmd.AddValue("probeBudget", "Probes/slot the router's single radio can afford", probeBudget);
  cmd.AddValue("lambda", "Lagrange shadow price for the forwarding threshold", lambda);
  cmd.AddValue("dutyLow", "Lower bound of producer duty-cycle probability D_TRUE", dutyLow);
  cmd.AddValue("dutyHigh", "Upper bound of producer duty-cycle probability D_TRUE", dutyHigh);
  cmd.AddValue("linkLow", "Lower bound of per-producer link success probability N_LINK", linkLow);
  cmd.AddValue("linkHigh", "Upper bound of per-producer link success probability N_LINK", linkHigh);
  cmd.AddValue("cachePolicy", "Content Store replacement policy: lru | lu | calu", cachePolicy);
  cmd.AddValue("popularityLinkCorr",
              "Force popular content (low producer index) onto the worst links instead of "
              "drawing link quality independently of popularity (Remark 4's regime)",
              popularityLinkCorr);
  cmd.AddValue("oracleInfo", "Hand the strategy/cache policy the true D_TRUE/N_LINK/RHO per "
              "producer (pacer/engine.py's ORACLE/FRESH info source); false reproduces this "
              "file's original flat-globals fallback", oracleInfo);
  cmd.AddValue("demandWeighted", "false = FRESH (force the demand term to 1)", demandWeighted);
  cmd.AddValue("rngRun", "ns-3 RngRun (independent seed)", rngRun);
  cmd.AddValue("probeCountFile", "If set, dump per-producer probe counts (M_c) here", probeCountFile);
  cmd.Parse(argc, argv);

  RngSeedManager::SetRun(rngRun);

  Config::SetDefault("ns3::PointToPointNetDevice::DataRate", StringValue("10Mbps"));
  Config::SetDefault("ns3::PointToPointChannel::Delay", StringValue("2ms"));

  Time slot = MilliSeconds(slotMs);
  Time period = MilliSeconds(static_cast<int64_t>(slotMs) * tdSlots); // T_D in real time
  double simSeconds = slot.GetSeconds() * nSlots;

  // ---------------- Topology: star (1 router + N producers + C consumers) ----------------
  NodeContainer routerContainer;
  routerContainer.Create(1);
  Ptr<Node> router = routerContainer.Get(0);

  NodeContainer producers;
  producers.Create(nProducers);
  NodeContainer consumers;
  consumers.Create(nConsumers);

  PointToPointHelper p2p;

  Ptr<UniformRandomVariable> worldRand = CreateObject<UniformRandomVariable>();
  worldRand->SetStream(1);

  const ndn::Name rootPrefix("/maclarn");
  std::vector<ndn::Name> producerNames(nProducers + 1); // 1-based, matching GetNextSeq()'s [1, N]
  std::vector<double> dutyCycles(nProducers + 1);
  std::vector<double> linkSuccessRates(nProducers + 1);

  // Oracle popularity, matching pacer/world.py's make_world(): p_pop[i] = i^-S / sum(k^-S),
  // world.RHO[i] = C * GAMMA * p_pop[i] is a *per-slot* rate; dividing by the slot's real
  // duration converts it to the continuous Interests/sec rate ConsumerZipfBernoulli actually
  // drives (SlotProbability=gamma fires every SlotDuration=slot per consumer).
  double zipfSum = 0.0;
  for (uint32_t i = 1; i <= nProducers; i++) {
    zipfSum += std::pow(static_cast<double>(i), -zipfS);
  }
  double continuousDemandRate = nConsumers * gamma / slot.GetSeconds();

  // Links + per-producer world parameters are set up first; NDN stack, routing, and
  // applications are installed further below, strictly in that order (see the comment by
  // leafHelper/routerHelper below for why the ordering matters).
  for (uint32_t i = 1; i <= nProducers; i++) {
    NetDeviceContainer devices = p2p.Install(router, producers.Get(i - 1));

    dutyCycles[i] = worldRand->GetValue(dutyLow, dutyHigh);
    if (popularityLinkCorr) {
      // Producer index doubles as Zipf popularity rank (index 1 = most popular, per
      // ConsumerZipfBernoulli's GetNextSeq()); rank linearly from linkLow (rank 1) to
      // linkHigh (rank N), i.e. the most popular content sits behind the worst link.
      double frac = nProducers > 1 ? static_cast<double>(i - 1) / (nProducers - 1) : 0.0;
      linkSuccessRates[i] = linkLow + frac * (linkHigh - linkLow);
    }
    else {
      linkSuccessRates[i] = worldRand->GetValue(linkLow, linkHigh);
    }

    // Lossy link (Assumption 3): drop Interests arriving at the producer with probability
    // 1 - N_LINK. Applied to the producer-side device so it gates probe delivery directly.
    Ptr<PointToPointNetDevice> producerDevice = DynamicCast<PointToPointNetDevice>(devices.Get(1));
    Ptr<RateErrorModel> errorModel = CreateObject<RateErrorModel>();
    errorModel->SetAttribute("ErrorUnit", StringValue("ERROR_UNIT_PACKET"));
    errorModel->SetAttribute("ErrorRate", DoubleValue(1.0 - linkSuccessRates[i]));
    producerDevice->SetAttribute("ReceiveErrorModel", PointerValue(errorModel));

    ndn::Name contentName(rootPrefix);
    contentName.appendSequenceNumber(i);
    producerNames[i] = contentName;

    if (cachePolicy == "calu") {
      nfd::cs::MaclarnLuPolicy::SetLinkWeight(contentName, 1.0 / linkSuccessRates[i]);
    }

    if (oracleInfo) {
      // pacer/engine.py's run_simulation(): ORACLE/FRESH are handed world.D_TRUE[c],
      // world.N_LINK[c] and world.RHO[c] directly (info=="oracle") -- see
      // MaclarnStrategy::SetOracleInfo()'s comment for why this scenario does the same.
      double pPop = std::pow(static_cast<double>(i), -zipfS) / zipfSum;
      double rho = continuousDemandRate * pPop;
      nfd::fw::MaclarnStrategy::SetOracleInfo(contentName, dutyCycles[i], linkSuccessRates[i], rho);
      nfd::cs::MaclarnLuPolicy::SetOracleRho(contentName, rho);
    }
  }

  for (uint32_t c = 0; c < nConsumers; c++) {
    p2p.Install(router, consumers.Get(c));
  }

  // ---------------- NDN stack ----------------
  // NOTE: StackHelper::Install() schedules the actual per-node install (doInstall) to run at
  // simulated time 0 via Simulator::ScheduleWithContext, which captures the helper *object*,
  // not a snapshot of its current settings -- so reusing one StackHelper with different
  // setCsSize()/setPolicy() calls between Install() calls would make every node pick up
  // whichever settings were on the helper *last*, not the settings at each Install() call.
  // Two separate StackHelper instances keep the leaf (no cache) and router (MACLaRN cache)
  // configurations properly isolated regardless of scheduling order.
  ndn::StackHelper leafHelper;
  leafHelper.setCsSize(0);
  leafHelper.Install(producers);
  leafHelper.Install(consumers);

  ndn::StackHelper routerHelper;
  routerHelper.setPolicy(cachePolicy == "lru" ? "nfd::cs::lru" : "nfd::cs::maclarn-lu");
  routerHelper.setCsSize(cacheSize);
  routerHelper.Install(router);

  // NFD's Strategy::parseInstanceName() locates parameters by scanning backward for a
  // version-marked component -- everything after it is "parameters", everything up to and
  // including it is the "strategy name" used for registry lookup. Without an explicit version
  // component here, the whole string (params included) is treated as an unregistered strategy
  // name and StrategyChoiceHelper::InstallAll() fails *silently* (logged as "cannot-create
  // Strategy not registered"), leaving whatever strategy was already active (best-route, NFD's
  // own default) in place instead of MaclarnStrategy. appendVersion(1) matches
  // MaclarnStrategy::getStrategyName()'s own ".appendVersion(1)".
  ndn::Name strategyName("/localhost/nfd/strategy/maclarn");
  strategyName.appendVersion(1);
  strategyName.append("probe-budget~" + std::to_string(probeBudget));
  strategyName.append("lambda~" + std::to_string(lambda));
  strategyName.append("slot-duration~" + std::to_string(static_cast<int64_t>(slot.GetMilliSeconds())));
  strategyName.append("period~" + std::to_string(static_cast<int64_t>(period.GetMilliSeconds())));
  strategyName.append(std::string("demand-weighted~") + (demandWeighted ? "1" : "0"));
  // Install(node, ...), NOT InstallAll() -- InstallAll() is Install(NodeContainer::GetGlobal(),
  // ...), i.e. it puts a *separate* MaclarnStrategy instance (its own token bucket, its own
  // per-name belief map) on every node in the topology, producers and consumers included, not
  // just the router. A consumer's own outgoing Interest is a locally-incoming Interest to its
  // own node's forwarding pipeline (m_appLink->onReceiveInterest), so with InstallAll() every
  // consumer was independently gain-checking and budget-throttling its own traffic before it
  // ever reached the router -- 200+ extra, uncoordinated copies of the energy-budget policy the
  // model only intends to run once, at the router. Confirmed via NS_LOG=ndn-cxx.nfd.MaclarnStrategy:
  // the constructor log line fired once per node (matching node count exactly), and belief was
  // visibly resetting to the fresh D_TRUE prior between consecutive requests for the same name --
  // each node's own instance, touched rarely, never accumulated state the way the router's
  // instance should. See docs/VALIDATION.md.
  ndn::StrategyChoiceHelper::Install(router, rootPrefix, strategyName);

  // ---------------- Global routing ----------------
  ndn::GlobalRoutingHelper globalRouting;
  globalRouting.InstallAll();
  for (uint32_t i = 1; i <= nProducers; i++) {
    globalRouting.AddOrigin(producerNames[i].toUri(), producers.Get(i - 1));
  }

  // ---------------- Producers: one content each, duty-cycled, behind a lossy link ----------------
  // Installed only now, after the NDN stack is on every node -- ndn::AppHelper::Install(),
  // like StackHelper::Install(), defers the actual app creation to simulated time 0, so it must
  // be scheduled *after* the stack installs to run after them at that same simulated time.
  for (uint32_t i = 1; i <= nProducers; i++) {
    ndn::AppHelper producerHelper("ns3::ndn::DutyCycleProducer");
    producerHelper.SetPrefix(producerNames[i].toUri());
    producerHelper.SetAttribute("PayloadSize", StringValue("1024"));
    producerHelper.SetAttribute("Freshness", TimeValue(period));
    producerHelper.SetAttribute("DutyCycle", DoubleValue(dutyCycles[i]));
    producerHelper.SetAttribute("Period", TimeValue(period));
    producerHelper.Install(producers.Get(i - 1));
  }

  // ---------------- Consumers: Zipf-popular, slotted-Bernoulli demand ----------------
  // SlotDuration is the discrete slot (world.py's arrival tick), *not* the duty-cycle period --
  // see this file's header comment on the slot/period mapping.
  ndn::AppHelper consumerHelper("ns3::ndn::ConsumerZipfBernoulli");
  consumerHelper.SetPrefix(rootPrefix.toUri());
  consumerHelper.SetAttribute("NumberOfContents", StringValue(std::to_string(nProducers)));
  consumerHelper.SetAttribute("q", StringValue("0"));
  consumerHelper.SetAttribute("s", StringValue(std::to_string(zipfS)));
  consumerHelper.SetAttribute("SlotDuration", TimeValue(slot));
  consumerHelper.SetAttribute("SlotProbability", DoubleValue(gamma));
  consumerHelper.SetAttribute("LifeTime", TimeValue(slot));
  consumerHelper.Install(consumers);

  ndn::GlobalRoutingHelper::CalculateRoutes();

  // ---------------- Instrumentation: per-producer probe counts (M_c) + totals ----------------
  // MaclarnStrategy::afterProbeSent/afterProbeOutcome fire only for actual probes (not
  // already-confirmed forwards or, since a CS hit never reaches the strategy at all, cache
  // hits) -- see the strategy header's comment. Counting them here gives fig:mcrank's M_c
  // directly, and total successes lets HR be derived without CsTracer (a stub in this ndnSIM
  // release, see results/README.md's Metrics section): hits = delivered - probeSuccesses.
  std::map<ndn::Name, uint32_t> probeCounts;
  uint64_t totalProbes = 0, totalProbeSuccesses = 0;
  {
    Ptr<ndn::L3Protocol> routerL3 = router->GetObject<ndn::L3Protocol>();
    nfd::fw::Strategy& active =
      routerL3->getForwarder()->getStrategyChoice().findEffectiveStrategy(rootPrefix);
    auto* maclarn = dynamic_cast<nfd::fw::MaclarnStrategy*>(&active);
    NS_ASSERT_MSG(maclarn != nullptr, "expected MaclarnStrategy to be active on " << rootPrefix);
    maclarn->afterProbeSent.connect([&probeCounts, &totalProbes](const ndn::Name& name) {
      probeCounts[name]++;
      totalProbes++;
    });
    maclarn->afterProbeOutcome.connect(
      [&totalProbeSuccesses](const ndn::Name&, bool answered) {
        if (answered) {
          totalProbeSuccesses++;
        }
      });
  }

  Simulator::Stop(Seconds(simSeconds));

  ndn::CsTracer::InstallAll("cs-trace.txt", Seconds(1));
  ndn::L3RateTracer::InstallAll("rate-trace.txt", Seconds(1));
  ndn::AppDelayTracer::InstallAll("app-delays.txt");

  Simulator::Run();

  // PROBE_TOTALS is always printed (parsed from stdout/run.log); the per-producer breakdown is
  // only written to disk when --probeCountFile is given, to avoid clutter on ordinary sweeps.
  std::cout << "PROBE_TOTALS probes=" << totalProbes << " successes=" << totalProbeSuccesses
            << std::endl;
  if (!probeCountFile.empty()) {
    std::ofstream out(probeCountFile);
    for (uint32_t i = 1; i <= nProducers; i++) {
      out << i << " " << probeCounts[producerNames[i]] << "\n";
    }
  }

  Simulator::Destroy();

  return 0;
}

} // namespace ns3

int
main(int argc, char* argv[])
{
  return ns3::main(argc, argv);
}
