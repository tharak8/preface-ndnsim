/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/**
 * ndn-maclarn-contention.cpp
 *
 * Verification steps 2-5 of can-we-address-the-cozy-acorn.md: the same MACLaRN scenario as
 * examples/ndn-maclarn-simulation.cpp, but with the router and all producers sharing a real
 * IEEE 802.15.4 (lr-wpan) medium instead of dedicated point-to-point links, so CSMA-CA
 * contention, backoff and collisions are real physics rather than assumed away. Consumers stay
 * on point-to-point links behind the router, per the plan's topology note -- contention belongs
 * on the producer side, where the paper argues it matters.
 *
 * Per-producer link quality (n_i) is still *imposed* via DutyCycleProducer's LinkSuccessRate
 * attribute (an independent Bernoulli drop layered on top of whatever the real channel already
 * did), identically to the point-to-point scenario's RateErrorModel -- so contention is the
 * only new physics versus examples/ndn-maclarn-simulation.cpp, not an emergent link quality.
 *
 * Deliberate extra simplification versus the point-to-point scenario: lr-wpan's NetDevice has a
 * hard, unraisable 114-byte MAC payload ceiling (no fragmentation -- LrWpanNetDevice::Send()
 * just drops anything bigger and logs "Fragmentation is needed"), so PayloadSize defaults much
 * smaller here than the point-to-point run's 1024 bytes. This is realistic for the constrained
 * devices 802.15.4 targets, not a workaround; it's called out here because it's a real
 * difference in what's being measured, not because it's a limitation to hide.
 *
 * Arms (--strategy): "maclarn" (PACER), "fresh" (same strategy, demand weight forced to 1,
 * i.e. Remark 4's s=0 reduction), "best-route" (stock NFD, no MACLaRN code at all -- the third
 * comparison arm in can-we-address-the-cozy-acorn.md Sec. 4).
 *
 * Usage:
 *     ./waf --run="ndn-maclarn-contention --strategy=maclarn --nProducers=20"
 */

#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/point-to-point-module.h"
#include "ns3/mobility-module.h"
#include "ns3/lr-wpan-module.h"
#include "ns3/ndnSIM-module.h"

#include "ns3/ndnSIM/NFD/daemon/table/cs-policy-maclarn.hpp"
#include "ns3/ndnSIM/NFD/daemon/fw/maclarn-strategy.hpp"
#include "ns3/ndnSIM/utils/energy-tracer.hpp"

#include <cmath>
#include <string>
#include <vector>

namespace ns3 {

int
main(int argc, char* argv[])
{
  // ---------------- Parameters (mirrors ndn-maclarn-simulation.cpp's) ----------------
  uint32_t nProducers = 20;
  uint32_t nConsumers = 75;
  double gamma = 0.1;
  double zipfS = 0.8;
  // T_D=400ms per can-we-address-the-cozy-acorn.md Sec. 2's parameter mapping. (Originally
  // 1.0s, which -- before MaclarnStrategy read oracle-true rho via SetOracleInfo -- made the
  // strategy's old EWMA-based demand estimate initialize to exactly FRESH's forced constant at
  // that specific period value, making the two arms coincide on every name's first-ever probe.
  // That estimator is gone now (oracle rho replaced it), but 0.4s matches the plan either way.)
  double periodSeconds = 0.4;
  uint32_t cacheSize = 10;
  uint32_t probeBudget = 5;
  // Re-calibrated after the oracle-info gain-formula fix (SetOracleInfo/SetOracleRho -- the
  // extra n_i factor and the switch from EWMA-estimated to true rho both pull gain down for
  // the same lambda). lambda=0.1 (the prior value) now abandons enough requests to trigger a
  // separate, pre-existing NFD NameTree/FIB bug under heavy PIT churn -- reproducibly crashes
  // (`Assertion failed: (nte != nullptr), function erase, file pit.cpp`) at several seeds; not
  // reproducible with best-route (which almost never rejects, hence far less PIT churn) at the
  // same seeds. Root cause not fixed (would mean patching NFD's NameTree, out of scope here).
  // 0.02 avoids the crash (verified clean across --RngRun 1-5) but is *too* low: the threshold
  // never binds regardless of rho_c, so maclarn/fresh forward everything and come out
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
  std::string strategy = "maclarn";   // maclarn | fresh | best-route
  uint32_t payloadSize = 20;          // must clear lr-wpan's 114-byte MAC payload ceiling
  double areaRadius = 5.0;            // meters; keeps every producer within radio range of the
                                       // router so real contention, not range, gates delivery

  CommandLine cmd;
  cmd.AddValue("nProducers", "Number of producers (catalogue size N)", nProducers);
  cmd.AddValue("nConsumers", "Number of consumers C", nConsumers);
  cmd.AddValue("gamma", "Per-consumer per-slot request probability", gamma);
  cmd.AddValue("zipfS", "Zipf skew exponent s", zipfS);
  cmd.AddValue("period", "Content lifetime / duty-cycle period, in seconds (T_D)", periodSeconds);
  cmd.AddValue("cacheSize", "Router Content Store capacity (C_H)", cacheSize);
  cmd.AddValue("probeBudget", "Probes/slot the router's single radio can afford", probeBudget);
  cmd.AddValue("lambda", "Lagrange shadow price for the forwarding threshold", lambda);
  cmd.AddValue("dutyLow", "Lower bound of producer duty-cycle probability D_TRUE", dutyLow);
  cmd.AddValue("dutyHigh", "Upper bound of producer duty-cycle probability D_TRUE", dutyHigh);
  cmd.AddValue("linkLow", "Lower bound of imposed per-producer link success probability", linkLow);
  cmd.AddValue("linkHigh", "Upper bound of imposed per-producer link success probability", linkHigh);
  cmd.AddValue("useCalu", "Weight cache utility by 1/N_LINK (CALU) instead of plain LU", useCalu);
  cmd.AddValue("popularityLinkCorr",
              "Force popular content (low producer index) onto the worst links", popularityLinkCorr);
  cmd.AddValue("simSeconds", "Simulation horizon, in seconds", simSeconds);
  cmd.AddValue("strategy", "Forwarding arm: maclarn | fresh | best-route", strategy);
  cmd.AddValue("payloadSize", "Producer Data payload size, in bytes (lr-wpan MTU is 114)",
              payloadSize);
  cmd.AddValue("areaRadius", "Radius (m) producers are scattered within around the router",
              areaRadius);
  cmd.Parse(argc, argv);

  Config::SetDefault("ns3::PointToPointNetDevice::DataRate", StringValue("10Mbps"));
  Config::SetDefault("ns3::PointToPointChannel::Delay", StringValue("2ms"));

  Time period = Seconds(periodSeconds);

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

  const ndn::Name rootPrefix("/maclarn");
  std::vector<ndn::Name> producerNames(nProducers + 1); // 1-based, matching GetNextSeq()'s [1, N]
  std::vector<double> dutyCycles(nProducers + 1);
  std::vector<double> linkSuccessRates(nProducers + 1);

  // Oracle popularity, matching pacer/world.py's make_world(): p_pop[i] = i^-S / sum(k^-S),
  // RHO[i] = C * GAMMA * p_pop[i]. world.py's C/GAMMA are per-*slot* quantities (1 slot = 1
  // discrete tick); this scenario has no discrete slot, so nConsumers*gamma/periodSeconds is
  // the equivalent continuous arrivals-per-second rate ConsumerZipfBernoulli actually drives
  // (SlotProbability=gamma fires every SlotDuration=period seconds per consumer), and
  // MaclarnStrategy's gain formula is in real seconds throughout (see remainingFreshness()),
  // so this is the value consistent with *this* scenario's own units, not a literal port of
  // world.py's slot-count scaling (which assumed N=50/C=200/T_D=40 specifically).
  double zipfSum = 0.0;
  for (uint32_t i = 1; i <= nProducers; i++) {
    zipfSum += std::pow(static_cast<double>(i), -zipfS);
  }
  double continuousDemandRate = nConsumers * gamma / period.GetSeconds();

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
      nfd::cs::MaclarnLuPolicy::SetLinkWeight(contentName, 1.0 / linkSuccessRates[i]);
    }

    // pacer/engine.py's run_simulation(): ORACLE/FRESH are handed world.D_TRUE[c],
    // world.N_LINK[c] and world.RHO[c] directly (info=="oracle"), not estimates of them --
    // see MaclarnStrategy::SetOracleInfo()'s comment for why this scenario does the same.
    double pPop = std::pow(static_cast<double>(i), -zipfS) / zipfSum;
    double rho = continuousDemandRate * pPop;
    nfd::fw::MaclarnStrategy::SetOracleInfo(contentName, dutyCycles[i], linkSuccessRates[i], rho);
    nfd::cs::MaclarnLuPolicy::SetOracleRho(contentName, rho);
  }

  // ---------------- NDN stack ---------------- (see ndn-maclarn-simulation.cpp's comment on
  // why leaf/router StackHelpers must be two separate instances)
  ndn::StackHelper leafHelper;
  leafHelper.setCsSize(0);
  leafHelper.Install(producers);
  leafHelper.Install(consumers);

  ndn::StackHelper routerHelper;
  routerHelper.setPolicy("nfd::cs::maclarn-lu");
  routerHelper.setCsSize(cacheSize);
  routerHelper.Install(router);

  ndn::Name strategyName;
  if (strategy == "best-route") {
    strategyName = ndn::Name("/localhost/nfd/strategy/best-route");
  }
  else {
    // "maclarn" and "fresh" are the same registered strategy; FRESH just sets
    // demand-weighted~false (Remark 4's reduction -- see maclarn-strategy.hpp).
    strategyName = ndn::Name("/localhost/nfd/strategy/maclarn");
    strategyName.appendVersion(1);
    strategyName.append("probe-budget~" + std::to_string(probeBudget));
    strategyName.append("lambda~" + std::to_string(lambda));
    strategyName.append("slot-duration~"
                        + std::to_string(static_cast<int64_t>(period.GetMilliSeconds())));
    strategyName.append(std::string("demand-weighted~") + (strategy == "fresh" ? "0" : "1"));
  }
  ndn::StrategyChoiceHelper::InstallAll(rootPrefix, strategyName);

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
  consumerHelper.SetAttribute("SlotDuration", TimeValue(period));
  consumerHelper.SetAttribute("SlotProbability", DoubleValue(gamma));
  consumerHelper.Install(consumers);

  ndn::GlobalRoutingHelper::CalculateRoutes();

  // ---------------- Energy: router + every producer's lr-wpan radio ----------------
  auto energyTracers = ndn::EnergyTracer::InstallAll(wirelessNodes, "energy-trace.txt");
  if (strategy != "best-route") {
    Ptr<ndn::L3Protocol> routerL3 = router->GetObject<ndn::L3Protocol>();
    nfd::fw::Strategy& active =
      routerL3->getForwarder()->getStrategyChoice().findEffectiveStrategy(rootPrefix);
    auto* maclarn = dynamic_cast<nfd::fw::MaclarnStrategy*>(&active);
    NS_ASSERT_MSG(maclarn != nullptr, "expected MaclarnStrategy to be active on " << rootPrefix);
    energyTracers[0]->ConnectStrategy(*maclarn); // index 0: router, per wirelessNodes' order
  }

  Simulator::Stop(Seconds(simSeconds));

  ndn::CsTracer::InstallAll("cs-trace.txt", Seconds(1));
  ndn::L3RateTracer::InstallAll("rate-trace.txt", Seconds(1));
  ndn::AppDelayTracer::InstallAll("app-delays.txt");

  Simulator::Run();
  Simulator::Destroy();

  return 0;
}

} // namespace ns3

int
main(int argc, char* argv[])
{
  return ns3::main(argc, argv);
}
