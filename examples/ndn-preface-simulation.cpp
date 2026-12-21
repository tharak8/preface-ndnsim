/* -*- Mode:C++; c-file-style:"gnu"; indent-tabs-mode:nil; -*- */
/**
 * ndn-preface-simulation.cpp
 *
 * The PreFACE energy-constrained retrieval model on a point-to-point topology. See
 * docs/PreFACE.md for the model and docs/CORRECTNESS.md for the semantics that are easy to
 * get wrong.
 *
 * Topology: a single star -- one router, N producer leaves, C consumer leaves.
 *
 *     producer_1 .. producer_N --\                          /-- consumer_1 .. consumer_C
 *                                  >------------ router ----<
 *
 * ---------------------------------------------------------------------------------------
 * Units, and why they matter
 * ---------------------------------------------------------------------------------------
 * The model is discrete-time: one tick = one *slot*, and both T_D (content lifetime =
 * duty-cycle period) and the arrival rate rho are expressed in slot units. This scenario maps
 * one slot to --slotMs of real time, so:
 *
 *   T_D (real)     = --tdSlots * --slotMs      horizon (real) = --nSlots * --slotMs
 *   rho (per slot) = C * gamma * p_c           <- handed to the strategy as-is
 *
 * rho must stay per *slot*, because PrefaceStrategy's gain multiplies it by a residual
 * freshness measured in slots and compares the product against lambda. Passing a per-second
 * rho (which this file used to do) inflates the demand term by 1/slotSeconds -- 100x at the
 * default 10 ms slot -- so a calibrated lambda gates essentially nothing, every content in
 * the catalogue stays permanently above threshold, and the demand weighting the whole design
 * rests on stops discriminating. See
 * docs/CORRECTNESS.md.
 *
 * ---------------------------------------------------------------------------------------
 * Duty-cycle phase
 * ---------------------------------------------------------------------------------------
 * The paper's system model has one common period: every producer redraws its on/off state at
 * the same boundaries, so --stagger defaults to false and every phase is 0. --stagger=true
 * gives each producer an independent phase, uniform over the period (the default before
 * 2026-11-14). The phase is drawn either way, so a given --worldSeed draws the same d_i and
 * beta_i with or without staggering. Each producer's phase reaches DutyCycleProducer's
 * PhaseOffset, and the *same* phase is handed to
 * PrefaceStrategy::SetOracleInfo() so the router's belief resets land exactly on the
 * producer's own toggle boundaries -- otherwise Assumption 3 ("confirmed on for the rest of
 * this period") is asserted across a toggle.
 *
 * ---------------------------------------------------------------------------------------
 * Metrics
 * ---------------------------------------------------------------------------------------
 * SAT/HR/delay are taken from the router's own Content Store signals and PrefaceStrategy's
 * episode instrumentation, not from ndnSIM's tracers:
 *
 *   issued  = CS hits + CS misses at the router
 *   hits    = CS hits
 *   served  = hits + requests aggregated behind every fetched episode
 *
 * The tracers cannot express this. NFD's CsTracer is a stub in this ndnSIM release, and
 * AppDelayTracer undercounts deliveries because ndn::Consumer keys its per-request state by
 * sequence number while ConsumerZipfMandelbrot reuses the content index as that sequence
 * number, collapsing two concurrent requests for one content from one consumer into a single
 * FullDelay event. They are still available behind --traces (off by default: rate-trace.txt
 * alone runs to 150-300 MB at paper scale).
 *
 * Usage:
 *     ./waf --run="ndn-preface-simulation --nProducers=50 --nConsumers=200 --gamma=0.05"
 */

#include <numeric>
#include <random>
#include <cmath>

#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/point-to-point-module.h"
#include "ns3/ndnSIM-module.h"

#include "ns3/ndnSIM/NFD/daemon/table/cs-policy-preface.hpp"
#include "ns3/ndnSIM/NFD/daemon/table/cs-policy-retention.hpp"
#include "ns3/ndnSIM/NFD/daemon/fw/preface-strategy.hpp"
#include "ns3/ndnSIM/NFD/daemon/fw/best-route-strategy.hpp"
#include "ns3/ndnSIM/NFD/daemon/fw/multicast-strategy.hpp"
#include "ns3/ndnSIM/NFD/daemon/fw/asf-strategy.hpp"
#include "ns3/ndnSIM/NFD/daemon/fw/one-shot.hpp"
#include "ns3/ndnSIM/model/ndn-l3-protocol.hpp"
#include "ns3/ndnSIM/NFD/daemon/table/pit-entry.hpp"
#include "ns3/ndnSIM/NFD/daemon/table/pit.hpp"
#include "ns3/ndnSIM/NFD/daemon/face/face-common.hpp"

#include <algorithm>
#include <cmath>
#include <csignal>
#include <cstdlib>
#include <cstring>
#include <execinfo.h>
#include <fstream>
#include <iomanip>
#include <map>
#include <string>
#include <unistd.h>
#include <vector>

namespace ns3 {

/// Print a native backtrace on abort. NFD asserts (e.g. pit.cpp's `nte != nullptr`) raise
/// SIGABRT, and lldb needs interactive authorisation on macOS, so this is the only way to see
/// where such a crash came from in a batch sweep.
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

/// CFPC's interval boundary. A free function rather than a lambda: ns-3's MakeEvent overloads
/// are ambiguous for a capture-less lambda.
static void
CfpcTick()
{
  nfd::cs::CfpcPolicy::Tick();
}

/// LU/CALU with estimated popularity (--csRho=estimated): every content request is counted,
/// and on CFPC's interval boundary each item's count is folded into an EWMA with CFPC's own
/// weight, so the two rules estimate demand from the same requests at the same rate.
static std::map<ndn::Name, double> g_luCounts;
static std::map<ndn::Name, double> g_luEwma;
static std::vector<ndn::Name> g_luNames;
static double g_luIntervalSlots = 1.0;
constexpr double LU_EST_ALPHA = 0.125;   // = CFPC_ALPHA (cs-policy-retention.cpp)

static void
LuEstNote(const ndn::Name& name)
{
  for (const auto& c : g_luNames) {
    if (c.isPrefixOf(name)) {
      g_luCounts[c] += 1.0;
      return;
    }
  }
}

static void
LuEstTick()
{
  for (const auto& c : g_luNames) {
    double& e = g_luEwma[c];
    e = (1 - LU_EST_ALPHA) * e + LU_EST_ALPHA * g_luCounts[c];
    g_luCounts[c] = 0.0;
    nfd::cs::PrefaceLuPolicy::SetOracleRho(c, e / g_luIntervalSlots);
  }
}

/// A link whose losses arrive in bursts instead of independently.
///
/// Assumption 5 makes each probe an independent Bernoulli(n_i) trial, and that independence is
/// exactly what makes the router's belief update (2) an exact posterior: a failed probe is
/// then evidence about sleep and nothing else. Real low-power links fade, so a failure run can
/// be entirely link-driven, and the belief charges it to the producer's duty cycle. This model
/// imposes that violation while holding everything the arms are compared on fixed.
///
/// It is a Gilbert chain over two states, good (delivers) and bad (drops), advanced once per
/// arriving packet. With delivery probability n and burst parameter zeta,
///
///     P(good -> bad) = (1 - zeta)(1 - n),   P(bad -> good) = (1 - zeta) n,
///
/// so stationary P(good) = n exactly and the chain's second eigenvalue is 1 - (1 - zeta) =
/// zeta. The outcome is deterministic given the state, so zeta *is* the lag-1 autocorrelation
/// of the success indicator. Long-run loss is therefore identical to RateErrorModel's at the
/// same n, and only the clustering of it changes -- the same discipline WakeSchedule follows
/// on the availability side. Mean bad run is 1/((1 - zeta) n) packets.
///
/// zeta = 0 is not merely equivalent to the i.i.d. channel, it is unreachable: the scenario
/// installs a plain RateErrorModel there, so a zeta = 0 sweep reproduces the existing runs bit
/// for bit rather than merely in distribution.
class GilbertErrorModel : public ErrorModel {
public:
  static TypeId
  GetTypeId()
  {
    static TypeId tid = TypeId("ns3::GilbertErrorModel")
                          .SetParent<ErrorModel>()
                          .SetGroupName("Network")
                          .AddConstructor<GilbertErrorModel>();
    return tid;
  }

  /// Start the chain in its stationary distribution, so no burn-in is needed and realized loss
  /// over any horizon is unbiased for 1 - success.
  void
  Setup(double success, double zeta)
  {
    m_success = success;
    m_zeta = zeta;
    m_rv = CreateObject<UniformRandomVariable>();
    m_good = m_rv->GetValue() < m_success;
  }

private:
  bool
  DoCorrupt(Ptr<Packet>) override
  {
    // The current state decides this packet, then the chain advances. Splitting it that way is
    // what makes the stationary initialisation correct for the first packet too.
    const bool delivered = m_good;
    const double flip = m_good ? (1.0 - m_zeta) * (1.0 - m_success)
                               : (1.0 - m_zeta) * m_success;
    if (m_rv->GetValue() < flip) {
      m_good = !m_good;
    }
    return !delivered;
  }

  void
  DoReset() override
  {
  }

  double m_success = 1.0;
  double m_zeta = 0.0;
  bool m_good = true;
  Ptr<UniformRandomVariable> m_rv;
};

NS_OBJECT_ENSURE_REGISTERED(GilbertErrorModel);

int
main(int argc, char* argv[])
{
  ::signal(SIGABRT, AbortBacktrace);
  ::signal(SIGSEGV, AbortBacktrace);

  // ---------------- Parameters (forwarding_suite(): N=50, C=200, gamma=0.05, s=0.8,
  // T_D=40 slots, C_ENERGY=1.0, B=5.0 -> probeBudget=5, C_H=10, T_SLOTS=20000) -------------
  uint32_t nProducers = 50;    // N: catalogue size = number of producers (Assumption 1)
  uint32_t nConsumers = 200;   // C: consumers
  double gamma = 0.05;         // per-consumer per-slot request probability
  double zipfS = 0.8;          // Zipf skew exponent
  double popTieTop = 0.0;      // fraction of the most popular items given one shared popularity
  uint32_t slotMs = 10;        // milliseconds per discrete slot (the arrival tick)
  uint32_t tdSlots = 40;       // T_D: content lifetime AND duty-cycle period length, in slots
  uint32_t nSlots = 20000;     // T_SLOTS: simulated horizon, in slots
  uint32_t cacheSize = 10;     // C_H: router cache capacity
  uint32_t probeBudget = 1;    // probes/slot the strategy plans: one per minislot
  uint32_t radioCap = 1;       // transmissions/slot the router's one radio can make
  double lambda = 2.0;         // LAM: Lagrange shadow price
  double dutyLow = 0.3, dutyHigh = 0.9;     // D_TRUE range
  double linkLow = 0.5, linkHigh = 0.95;    // N_LINK range
  double pfcGamma = 2.0, pfcBeta = 5.0, pfcTheta = 0.2, pfcEta = 0.2;
  std::string cachePolicy = "lru"; // "lru" (nfd::cs::lru -- forwarding_suite()'s RETENTION
                                   // default) | "lu" (Eq. 12) | "calu" (Eq. 18)
                                   // | "lfu" | "cfpc" (the conventional rules Sec. VII-J
                                   // compares against)
  // Which forwarding strategy the router runs. "preface" is this port's own; the other three
  // are stock NFD, used as deployed baselines. They have no probe/episode concept, so their
  // metrics come from the generic forwarder-signal accounting below rather than from
  // PrefaceStrategy's instrumentation.
  std::string strategy = "preface";
  uint32_t retxInitialMs = 0;  // best-route only: retransmission-suppression interval. 0 keeps
                               // NFD's own default (10ms), i.e. the strategy exactly as shipped
  bool linkBimodal = false;    // caching_suite(): N_LINK as two ramps meeting at the midpoint
  bool popularityLinkCorr = false; // Remark 4's "popular = lossy" regime
  double linkPopCorr = 0.0;    // kappa in [-1,1]: re-assign the drawn N_LINK over popularity ranks
  bool oracleInfo = true;      // wire SetOracleInfo()/SetOracleRho()
  std::string wakeSchedule = "bernoulli";   // see DutyCycleProducer::WakeSchedule
  double linkBurst = 0.0;      // see GilbertErrorModel; 0 keeps the i.i.d. RateErrorModel path
  bool demandWeighted = true;  // false = FRESH (Eq. 10's rho_c forced to 1)
  // Section VII: run the rule on its own estimates of d_i, n_i and rho_c instead of on the
  // values SetOracleInfo() registers. The duty-cycle *phase* stays oracle-known either way --
  // the router anchors its belief clock on the producer's period boundary, which Section VII
  // does not estimate -- so this is "estimated parameters", not "estimated everything".
  bool estimated = false;
  double beliefFloor = 0.0;    // Remark 9 remedy 1
  double explore = 0.0;        // Remark 9 remedy 2: epsilon-exploration
  double coverage = 0.0;       // Remark 9 remedy 3, priced into the index rather than forced
  double dualStep = 0.0;       // Eq. 5's projected dual descent; 0 = fixed price
  double dualTarget = 0.0;     // probes/slot the controller drives realized energy to
  std::string policy = "preface";// "preface" (this tree's own rule) | "la" (the
                               // naive one-attempt-per-period baseline)
  bool stagger = false;        // true: independent per-producer duty-cycle phase
  std::string csRho = "oracle";  // LU/CALU demand: "oracle" (true rho_c) | "estimated"
  bool retransmission = false; // consumer-side retx (the model has none)
  bool oneShot = false;        // NFD baselines: one probe per PIT entry, entry ends with its
                               // producer's period (NFD/daemon/fw/one-shot.hpp)
  bool traces = false;         // write cs-trace/rate-trace/app-delays (large; see header)
  uint32_t rngRun = 1;         // ns-3 RngRun (independent seed across sweep points)
  uint32_t worldSeed = 0;      // 0 -> rngRun. Seeds the producer-population draw *only*
  uint32_t trafficSeed = 0;    // 0 -> rngRun. Seeds arrivals, link loss and duty-cycle toggles
  uint32_t rdSlots = 0;        // R_D: residual-freshness cap credited to delivered content,
                               // in slots. 0 -> tdSlots (forwarding_suite(): R_D is None)
  std::string probeCountFile;  // per-producer probe counts (M_c, fig:mcrank)
  std::string freshnessClock = "publication"; // where residual freshness counts from: the
                               // producer's period start (Eq. rtof) or, legacy, "episode"
  std::string probeLogFile;    // per-probe/per-episode event log (Section V's stopping analysis)
  // ns-3's event-queue implementation. Profiling says this scenario spends most of its time
  // in Scheduler::Insert (ndn-cxx's scheduler shim reschedules its next-deadline event on
  // every event it runs), so a faster queue looked like free speed.
  //
  // It is NOT free, and the flag exists to record that. Measured at nSlots=4000, one seed:
  // "heap" runs 13% faster but returns *different* numbers (SAT 0.5190 vs 0.5267, issued
  // 39885 vs 39893), and "calendar" is far slower than the default here. Scheduler choice is
  // therefore a semantic choice in this scenario, not just a performance one -- do not switch
  // it to make a sweep finish sooner. "map" is the ns-3 default and what every result in
  // results/ and docs/CORRECTNESS.md was produced under; keep it.
  std::string scheduler = "map";

  CommandLine cmd;
  cmd.AddValue("nProducers", "Number of producers (catalogue size N)", nProducers);
  cmd.AddValue("nConsumers", "Number of consumers C", nConsumers);
  cmd.AddValue("gamma", "Per-consumer per-slot request probability", gamma);
  cmd.AddValue("zipfS", "Zipf skew exponent s", zipfS);
  cmd.AddValue("popTieTop", "Fraction f of the most popular items that share one popularity, their mean Zipf mass (0 = plain Zipf, 1 = uniform)", popTieTop);
  cmd.AddValue("slotMs", "Milliseconds per discrete slot (the arrival tick)", slotMs);
  cmd.AddValue("tdSlots", "Content lifetime / duty-cycle period, in slots (T_D)", tdSlots);
  cmd.AddValue("nSlots", "Simulated horizon, in slots (T_SLOTS)", nSlots);
  cmd.AddValue("cacheSize", "Router Content Store capacity (C_H)", cacheSize);
  cmd.AddValue("probeBudget", "Probes/slot the router's single radio can afford", probeBudget);
  cmd.AddValue("radioCap", "Interests/slot the router's single radio can transmit to the "
               "producers; any further Interest waits for a later slot (0 = no gate)", radioCap);
  cmd.AddValue("lambda", "Lagrange shadow price for the forwarding threshold", lambda);
  cmd.AddValue("dutyLow", "Lower bound of producer duty-cycle probability D_TRUE", dutyLow);
  cmd.AddValue("dutyHigh", "Upper bound of producer duty-cycle probability D_TRUE", dutyHigh);
  cmd.AddValue("linkLow", "Lower bound of per-producer link success probability N_LINK", linkLow);
  cmd.AddValue("linkHigh", "Upper bound of per-producer link success probability N_LINK", linkHigh);
  cmd.AddValue("cachePolicy",
               "Content Store replacement policy: lru | lu | calu | lfu | cfpc | pfc",
               cachePolicy);
  cmd.AddValue("pfcGamma", "PFC: request-history queue length as a multiple of the catalogue",
               pfcGamma);
  cmd.AddValue("pfcBeta", "PFC: threshold scale beta (their Eq. 5)", pfcBeta);
  cmd.AddValue("pfcTheta", "PFC: freshness weight theta (their Eq. 5)", pfcTheta);
  cmd.AddValue("pfcEta", "PFC: distance weight eta (their Eq. 5)", pfcEta);
  cmd.AddValue("strategy", "Forwarding strategy: preface | best-route | multicast | asf. The "
               "last three are stock NFD, measured as deployed", strategy);
  cmd.AddValue("retxInitialMs", "best-route: retransmission-suppression interval in ms "
               "(0 = NFD's shipped default). This is BestRoute's energy knob -- how often an "
               "aggregated, unsatisfied Interest is forwarded again", retxInitialMs);
  cmd.AddValue("oneShot", "best-route/multicast/asf: forward once per PIT entry, never "
               "re-forward on later arrivals, and drop the entry at its producer's period end",
               oneShot);
  cmd.AddValue("linkBimodal", "Draw N_LINK as two ramps meeting at the midpoint "
               "(caching_suite()'s N_LINK_BIMODAL) instead of uniformly", linkBimodal);
  cmd.AddValue("popularityLinkCorr",
              "Force popular content onto the worst links (Remark 4's regime)",
              popularityLinkCorr);
  cmd.AddValue("linkPopCorr",
               "Correlation kappa in [-1,1] between popularity and link quality: the drawn "
               "N_LINK values are re-assigned over ranks by kappa*z(popularity) + "
               "sqrt(1-kappa^2)*noise. -1 puts the most popular content behind the worst "
               "links, +1 behind the best, 0 leaves the draw untouched "
               "(python: experiments/run_r41_link_popularity.py)",
               linkPopCorr);
  cmd.AddValue("oracleInfo", "Hand the strategy/cache policy the true D_TRUE/N_LINK/RHO/phase "
              "per producer, isolating the decision rule from estimation error", oracleInfo);
  cmd.AddValue("demandWeighted", "false = FRESH (force the demand term to 1)", demandWeighted);
  cmd.AddValue("estimated", "Run on the Section VII estimators instead of oracle d/n/rho "
               "(the duty-cycle phase stays known)", estimated);
  cmd.AddValue("beliefFloor", "Floor the belief at this value (Remark 9, remedy 1)", beliefFloor);
  cmd.AddValue("explore", "Probability of probing an item the threshold would abandon "
               "(Remark 9, remedy 2). Charged like any other probe", explore);
  cmd.AddValue("coverage", "Weight of the information bonus a poorly-observed producer "
               "carries in the gain (Remark 9, remedy 3). Priced: the probe competes for and "
               "spends budget like any other", coverage);
  cmd.AddValue("dualStep", "Step size for the projected dual descent on lambda; 0 holds the "
               "price fixed", dualStep);
  cmd.AddValue("dualTarget", "Probes/slot the dual controller drives realized energy to",
               dualTarget);
  cmd.AddValue("policy", "Forwarding rule: preface (the paper's own) | la (the naive "
               "one-attempt-per-duty-cycle-period baseline; ignores lambda and the probe "
               "budget, as published)", policy);
  cmd.AddValue("stagger", "Give each producer an independent duty-cycle phase; the default "
              "false is the system model's common period", stagger);
  cmd.AddValue("csRho", "Demand LU/CALU rank by: oracle (true rho_c) | estimated (EWMA of "
              "request counts on CFPC's interval, CFPC's weight)", csRho);
  cmd.AddValue("retransmission", "Let consumers retransmit unanswered Interests "
              "(the model never does; the router owns retries)", retransmission);
  cmd.AddValue("traces", "Write cs-trace.txt / rate-trace.txt / app-delays.txt", traces);
  cmd.AddValue("linkBurst",
               "Lag-1 autocorrelation zeta of the per-probe success indicator. 0 (default) "
               "installs the i.i.d. RateErrorModel the rest of the paper runs, so a zeta = 0 "
               "sweep reproduces those runs bit for bit. Above 0 the link becomes a Gilbert "
               "chain with the same stationary loss and mean bad run 1/((1-zeta) n_i): "
               "long-run loss is held fixed and only its clustering changes, which is what "
               "Assumption 5 and the belief update (2) assume away",
               linkBurst);
  cmd.AddValue("wakeSchedule",
              "Producer availability within a period: bernoulli (Assumption 3, and what "
              "every published result used) | deterministic | jittered. The last two hold "
              "long-run availability fixed and misspecify the belief update (2)",
              wakeSchedule);
  cmd.AddValue("rngRun", "ns-3 RngRun (independent seed)", rngRun);
  cmd.AddValue("scheduler", "ns-3 event scheduler: map (default, and what every published "
               "result used) | calendar | heap | pq. NOT interchangeable: the alternatives "
               "change the numbers, see the declaration", scheduler);
  cmd.AddValue("worldSeed", "Seed for the producer-population draw alone (0 = use rngRun). "
               "Separating this from --trafficSeed lets one population be held fixed while "
               "the traffic/loss realisation varies, and vice versa (tab:worlds)", worldSeed);
  cmd.AddValue("trafficSeed", "Seed for arrivals, link loss and duty-cycle toggles "
               "(0 = use rngRun)", trafficSeed);
  cmd.AddValue("rdSlots", "R_D: residual-freshness cap credited to delivered content, in "
               "slots (0 = use tdSlots). Scales J only; cache expiry still follows the "
               "Data FreshnessPeriod (= T_D)", rdSlots);
  cmd.AddValue("probeCountFile", "If set, dump per-producer probe counts (M_c) here", probeCountFile);
  cmd.AddValue("freshnessClock", "Where residual freshness counts from: \"publication\", the "
               "producer's period start (Eq. rtof), for the strategy's decision and deadline, "
               "the Data's FreshnessPeriod and the J credit; or \"episode\", the request that "
               "opened the episode (the behaviour before 2026-10-28)", freshnessClock);
  cmd.AddValue("probeLogFile", "If set, log every probe, probe outcome and episode end here",
               probeLogFile);
  cmd.Parse(argc, argv);
  if (freshnessClock != "publication" && freshnessClock != "episode") {
    NS_FATAL_ERROR("--freshnessClock must be publication or episode, got: " << freshnessClock);
  }
  const bool publicationClock = freshnessClock == "publication";

  if (worldSeed == 0) {
    worldSeed = rngRun;
  }
  if (trafficSeed == 0) {
    trafficSeed = rngRun;
  }
  // The residual cap: R_D if set, else T_D. Only the caching suite moves it.
  double residualCap = static_cast<double>(rdSlots > 0 ? rdSlots : tdSlots);

  // The world is drawn first, under --worldSeed, before anything else touches the RNG.
  {
    ObjectFactory schedFactory;
    const std::string typeId = scheduler == "map" ? "ns3::MapScheduler"
                             : scheduler == "heap" ? "ns3::HeapScheduler"
                             : scheduler == "pq" ? "ns3::PriorityQueueScheduler"
                             : "ns3::CalendarScheduler";
    schedFactory.SetTypeId(typeId);
    Simulator::SetScheduler(schedFactory);
  }

  RngSeedManager::SetRun(worldSeed);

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

  // The content-name root stays "/pacer" although the scheme is now PreFACE. It is part of every
  // Interest and Data name on the wire, so renaming it adds two bytes to each packet: that shifts
  // transmission times on the point-to-point links and, on the 127-byte 802.15.4 frames of the
  // contention scenario, changes results outright. Keeping it lets this binary reproduce the
  // recorded campaigns byte for byte. It is a wire-format constant, not the scheme's name.
  const ndn::Name rootPrefix("/pacer");
  std::vector<ndn::Name> producerNames(nProducers + 1); // 1-based, matching GetNextSeq()'s [1, N]
  std::vector<double> dutyCycles(nProducers + 1);
  std::vector<double> linkSuccessRates(nProducers + 1);
  std::vector<uint32_t> phaseSlots(nProducers + 1, 0);

  // Oracle popularity: p_c[i] = i^-S / sum(k^-S),
  // and RHO[i] = C * GAMMA * p_pop[i] -- a **per-slot** rate, handed to the strategy in
  // exactly those units (see this file's header).
  double zipfSum = 0.0;
  for (uint32_t i = 1; i <= nProducers; i++) {
    zipfSum += std::pow(static_cast<double>(i), -zipfS);
  }
  // p_pop[i], with the top round(popTieTop * N) ranks flattened to their mean (the consumers'
  // ZipfMandelbrot draw applies the same TieTop)
  std::vector<double> popOf(nProducers + 1, 0.0);
  for (uint32_t i = 1; i <= nProducers; i++) {
    popOf[i] = std::pow(static_cast<double>(i), -zipfS) / zipfSum;
  }
  {
    uint32_t k = static_cast<uint32_t>(std::lround(popTieTop * nProducers));
    if (k > 1) {
      double top = 0.0;
      for (uint32_t i = 1; i <= k; i++) top += popOf[i];
      for (uint32_t i = 1; i <= k; i++) popOf[i] = top / k;
    }
  }
  double slotDemandRate = nConsumers * gamma;   // C * gamma

  // ---------------- Producer population draw ---------------------------------------------
  // D_TRUE, N_LINK and OFFSET are drawn here and nowhere else, so the producer population
  // depends only on --worldSeed. tab:worlds compares arms across populations, which needs the
  // population to be selectable independently of the traffic realisation drawn on top of it.
  for (uint32_t i = 1; i <= nProducers; i++) {
    dutyCycles[i] = worldRand->GetValue(dutyLow, dutyHigh);
    if (popularityLinkCorr) {
      double frac = nProducers > 1 ? static_cast<double>(i - 1) / (nProducers - 1) : 0.0;
      linkSuccessRates[i] = linkLow + frac * (linkHigh - linkLow);
    }
    else if (linkBimodal) {
      // Bimodal link draw: the second half ramps low->mid, the first half high->mid,
      // so the two ramps meet in the middle of the catalogue.
      double mid = 0.5 * (linkLow + linkHigh);
      uint32_t nHi = nProducers / 2;
      uint32_t nLo = nProducers - nHi;
      uint32_t k = i - 1;
      if (k < nLo) {
        linkSuccessRates[i] = nLo > 1 ? linkLow + (mid - linkLow) * k / (nLo - 1) : linkLow;
      }
      else {
        uint32_t j = k - nLo;
        linkSuccessRates[i] = nHi > 1 ? linkHigh + (mid - linkHigh) * j / (nHi - 1) : linkHigh;
      }
    }
    else {
      linkSuccessRates[i] = worldRand->GetValue(linkLow, linkHigh);
    }
    // Phase offset, uniform over the period.
    // Drawn whether or not it is used, so the population does not depend on --stagger.
    double phaseDraw = worldRand->GetValue(0.0, static_cast<double>(tdSlots));
    phaseSlots[i] = stagger ? static_cast<uint32_t>(phaseDraw) % tdSlots : 0;
  }

  // Popularity-link correlation: only the assignment of the drawn link qualities to ranks
  // changes, on its own generator, so the population's other draws and the traffic RNG are
  // untouched and kappa = 0 reproduces the uncorrelated world exactly.
  if (linkPopCorr != 0.0) {
    std::mt19937_64 corrGen(50000 + worldSeed);
    std::normal_distribution<double> noise(0.0, 1.0);
    std::vector<double> links(nProducers), score(nProducers);
    double sd = nProducers / std::sqrt(12.0);
    for (uint32_t k = 0; k < nProducers; k++) {
      links[k] = linkSuccessRates[k + 1];
      double zPop = -(static_cast<double>(k) - (nProducers - 1) / 2.0) / sd;  // rank 1 = most popular
      score[k] = linkPopCorr * zPop + std::sqrt(1.0 - linkPopCorr * linkPopCorr) * noise(corrGen);
    }
    std::sort(links.begin(), links.end());
    std::vector<uint32_t> order(nProducers);
    std::iota(order.begin(), order.end(), 0);
    std::sort(order.begin(), order.end(), [&](uint32_t a, uint32_t b) { return score[a] < score[b]; });
    for (uint32_t r = 0; r < nProducers; r++) {
      linkSuccessRates[order[r] + 1] = links[r];   // lowest score gets the worst link
    }
  }

  if (oneShot) {
    nfd::fw::one_shot::Enable(::ndn::time::nanoseconds(period.GetNanoSeconds()));
  }
  for (uint32_t i = 1; i <= nProducers; i++) {
    ndn::Name contentName(rootPrefix);
    contentName.appendSequenceNumber(i);
    producerNames[i] = contentName;
    nfd::fw::one_shot::SetPhase(contentName, ::ndn::time::nanoseconds(
      MilliSeconds(static_cast<int64_t>(phaseSlots[i]) * slotMs).GetNanoSeconds()));

    if (cachePolicy == "calu") {
      // CALU (Eq. lu): rho_c R_c / (p^_i beta_i) -- the channel term here, the duty-cycle
      // term p^_i in {1, d_i} from the copy's age (cs-policy-preface.cpp).
      nfd::cs::PrefaceLuPolicy::SetLinkWeight(contentName, 1.0 / linkSuccessRates[i]);
      nfd::cs::PrefaceLuPolicy::SetDutyCycle(contentName, dutyCycles[i]);
    }

    if (oracleInfo) {
      double pPop = popOf[i];
      double rho = slotDemandRate * pPop;   // per slot -- see header
      auto phaseNs = ::ndn::time::nanoseconds(
        MilliSeconds(static_cast<int64_t>(phaseSlots[i]) * slotMs).GetNanoSeconds());
      nfd::fw::PrefaceStrategy::SetOracleInfo(contentName, dutyCycles[i], linkSuccessRates[i],
                                              rho, phaseNs);
      if (csRho == "oracle") {
        nfd::cs::PrefaceLuPolicy::SetOracleRho(contentName, rho);
      }
    }
    if (csRho == "estimated") {
      g_luNames.push_back(contentName);
      nfd::cs::PrefaceLuPolicy::SetOracleRho(contentName, 0.0);   // no requests seen yet
    }
  }

  // ---------------- Traffic realisation ---------------------------------------------------
  // Everything past this point -- per-packet link loss, arrival draws, duty-cycle toggles --
  // runs on --trafficSeed, laid on top of the population drawn above.
  RngSeedManager::SetRun(trafficSeed);

  for (uint32_t i = 1; i <= nProducers; i++) {
    NetDeviceContainer devices = p2p.Install(router, producers.Get(i - 1));

    // Lossy link (Assumption 3): drop Interests arriving at the producer with probability
    // 1 - n_i, so one probe is one Bernoulli(n_i) trial as the model specifies -- unless
    // --linkBurst asks for the correlated channel, which keeps that marginal and drops the
    // independence.
    Ptr<PointToPointNetDevice> producerDevice = DynamicCast<PointToPointNetDevice>(devices.Get(1));
    Ptr<ErrorModel> errorModel;
    if (linkBurst > 0.0) {
      // Same stationary loss, clustered: the belief update's independence assumption is what
      // is under test, not the loss rate. See GilbertErrorModel.
      Ptr<GilbertErrorModel> burst = CreateObject<GilbertErrorModel>();
      burst->Setup(linkSuccessRates[i], linkBurst);
      errorModel = burst;
    }
    else {
      Ptr<RateErrorModel> rate = CreateObject<RateErrorModel>();
      rate->SetAttribute("ErrorUnit", StringValue("ERROR_UNIT_PACKET"));
      rate->SetAttribute("ErrorRate", DoubleValue(1.0 - linkSuccessRates[i]));
      errorModel = rate;
    }
    producerDevice->SetAttribute("ReceiveErrorModel", PointerValue(errorModel));
  }

  for (uint32_t c = 0; c < nConsumers; c++) {
    p2p.Install(router, consumers.Get(c));
  }

  // ---------------- NDN stack ----------------
  // Two helper instances: StackHelper::Install() defers the per-node install to simulated
  // time 0 capturing the helper *object*, so reusing one helper with different
  // setCsSize()/setPolicy() calls would give every node whichever settings were set last.
  ndn::StackHelper leafHelper;
  leafHelper.setCsSize(0);
  leafHelper.Install(producers);
  leafHelper.Install(consumers);

  ndn::StackHelper routerHelper;
  std::string csPolicyName = "nfd::cs::lru";
  if (cachePolicy == "lu" || cachePolicy == "calu") {
    csPolicyName = "nfd::cs::preface-lu";
  }
  else if (cachePolicy == "lfu") {
    csPolicyName = "nfd::cs::preface-lfu";
  }
  else if (cachePolicy == "cfpc") {
    csPolicyName = "nfd::cs::preface-cfpc";
  }
  else if (cachePolicy == "pfc") {
    csPolicyName = "nfd::cs::preface-pfc";
  }
  else if (cachePolicy != "lru") {
    std::cerr << "FATAL: unknown --cachePolicy=" << cachePolicy << std::endl;
    return 1;
  }
  routerHelper.setPolicy(csPolicyName);
  if (cachePolicy == "calu" && freshnessClock == "publication") {
    // the age test needs the publication clock; under "episode" p^_i stays 1
    nfd::cs::PrefaceLuPolicy::SetPeriods(period.GetSeconds(),
                                         residualCap * static_cast<double>(slotMs) / 1000.0);
  }
  routerHelper.setCsSize(cacheSize);
  routerHelper.Install(router);

  // appendVersion(1) is required: parseInstanceName() locates parameters by scanning back for
  // a version component, and without one the whole string is treated as an unregistered
  // strategy name -- StrategyChoiceHelper then fails *silently* and best-route stays active.
  ndn::Name strategyName("/localhost/nfd/strategy/preface");
  strategyName.appendVersion(1);
  strategyName.append("probe-budget~" + std::to_string(probeBudget));
  strategyName.append("lambda~" + std::to_string(lambda));
  strategyName.append("slot-duration~" + std::to_string(slot.GetMilliSeconds()));
  strategyName.append("period~" + std::to_string(period.GetMilliSeconds()));
  // Where in each slot the strategy runs its ranked probe pass. Must be after the slot's
  // arrivals have crossed the 2 ms consumer link and early enough that a probe's ~9 ms round
  // trip lands inside the same slot, so an outcome resolves within its own slot, as the
  // per-slot model requires.
  strategyName.append("slot-offset~"
                      + std::to_string(std::max<int64_t>(1, slot.GetMilliSeconds() * 2 / 5)));
  strategyName.append(std::string("demand-weighted~") + (demandWeighted ? "1" : "0"));
  strategyName.append("clock~" + freshnessClock);
  strategyName.append(std::string("estimated~") + (estimated ? "1" : "0"));
  if (beliefFloor > 0.0) {
    strategyName.append("belief-floor~" + std::to_string(beliefFloor));
  }
  if (explore > 0.0) {
    strategyName.append("explore~" + std::to_string(explore));
  }
  if (coverage > 0.0) {
    strategyName.append("coverage~" + std::to_string(coverage));
  }
  if (dualStep > 0.0) {
    strategyName.append("dual-step~" + std::to_string(dualStep));
    strategyName.append("dual-target~" + std::to_string(dualTarget));
  }
  strategyName.append("policy~" + policy);
  // Install(router, ...), NOT InstallAll(): InstallAll() puts a separate PrefaceStrategy --
  // its own probe budget, its own belief map -- on every producer and consumer too, so every
  // consumer independently gain-checks and throttles its own traffic.
  if (strategy == "best-route") {
    strategyName = nfd::fw::BestRouteStrategy::getStrategyName();
    if (retxInitialMs > 0) {
      strategyName.append("retx-initial~" + std::to_string(retxInitialMs));
      // the exponential backoff would otherwise cap below the requested interval
      strategyName.append("retx-max~" + std::to_string(std::max(250u, retxInitialMs * 8)));
    }
  }
  else if (strategy == "multicast") {
    strategyName = nfd::fw::MulticastStrategy::getStrategyName();
  }
  else if (strategy == "asf") {
    strategyName = nfd::fw::AsfStrategy::getStrategyName();
  }
  else if (strategy != "preface") {
    std::cerr << "FATAL: unknown --strategy=" << strategy << std::endl;
    return 1;
  }
  ndn::StrategyChoiceHelper::Install(router, rootPrefix, strategyName);

  // ---------------- Global routing ----------------
  ndn::GlobalRoutingHelper globalRouting;
  globalRouting.InstallAll();
  for (uint32_t i = 1; i <= nProducers; i++) {
    globalRouting.AddOrigin(producerNames[i].toUri(), producers.Get(i - 1));
  }

  // ---------------- Producers: one content each, duty-cycled, behind a lossy link --------
  // Installed after the stack: AppHelper::Install() also defers to simulated time 0, so it
  // must be scheduled after the stack installs to run after them at that same time.
  for (uint32_t i = 1; i <= nProducers; i++) {
    ndn::AppHelper producerHelper("ns3::ndn::DutyCycleProducer");
    producerHelper.SetPrefix(producerNames[i].toUri());
    producerHelper.SetAttribute("PayloadSize", StringValue("1024"));
    // A cached copy stays fresh for R_D, which is T_D in every suite that leaves R_D unset
    // and 10x longer in the caching suite. The forwarding window stays T_D either way: that
    // is the episode clock, and it is set from --tdSlots.
    producerHelper.SetAttribute("Freshness",
      TimeValue(MilliSeconds(static_cast<int64_t>(residualCap) * slotMs)));
    producerHelper.SetAttribute("FreshnessClock", StringValue(freshnessClock));
    producerHelper.SetAttribute("DutyCycle", DoubleValue(dutyCycles[i]));
    producerHelper.SetAttribute("Period", TimeValue(period));
    producerHelper.SetAttribute("WakeSchedule", StringValue(wakeSchedule));
    producerHelper.SetAttribute("PhaseOffset",
      TimeValue(MilliSeconds(static_cast<int64_t>(phaseSlots[i]) * slotMs)));
    producerHelper.Install(producers.Get(i - 1));
  }

  // ---------------- Consumers: Zipf-popular, slotted-Bernoulli demand --------------------
  ndn::AppHelper consumerHelper("ns3::ndn::ConsumerZipfBernoulli");
  consumerHelper.SetPrefix(rootPrefix.toUri());
  consumerHelper.SetAttribute("NumberOfContents", StringValue(std::to_string(nProducers)));
  consumerHelper.SetAttribute("q", StringValue("0"));
  consumerHelper.SetAttribute("s", StringValue(std::to_string(zipfS)));
  consumerHelper.SetAttribute("TieTop", DoubleValue(popTieTop));
  consumerHelper.SetAttribute("SlotDuration", TimeValue(slot));
  consumerHelper.SetAttribute("SlotProbability", DoubleValue(gamma));
  // A request is worth chasing for T_D slots (the episode window), so its Interest
  // must stay live that long -- NFD only hands Data to in-records that have not expired, and
  // the strategy holds the PIT entry open for exactly this window.
  consumerHelper.SetAttribute("LifeTime", TimeValue(period));
  consumerHelper.SetAttribute("Retransmission", BooleanValue(retransmission));
  consumerHelper.Install(consumers);

  ndn::GlobalRoutingHelper::CalculateRoutes();

  // ---------------- Instrumentation ------------------------------------------------------
  std::map<ndn::Name, uint32_t> probeCounts;
  std::shared_ptr<std::ofstream> probeLog;          // --probeLogFile, flushed after Run()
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
  // Where a delivery's freshness clock starts. Under the publication clock that is the
  // producer's period boundary, phase + k * T_D, the slot its reading was published (Eq.
  // rtof); under the episode clock, the given fallback (the episode's opening or the fetch).
  std::map<ndn::Name, Time> phaseOf;
  for (uint32_t i = 1; i <= nProducers; i++) {
    phaseOf[producerNames[i]] = MilliSeconds(static_cast<int64_t>(phaseSlots[i]) * slotMs);
  }
  // The producer's period index at the current time (0 when the name has no producer phase).
  auto periodIndex = [&, period](const ndn::Name& name) -> int64_t {
    auto ph = phaseOf.find(name);
    if (ph == phaseOf.end()) {
      return 0;
    }
    return static_cast<int64_t>(
      std::floor((Simulator::Now() - ph->second).GetDouble() / period.GetDouble()));
  };
  auto clockOrigin = [&, period](const ndn::Name& name, Time fallback) {
    auto ph = phaseOf.find(name);
    if (!publicationClock || ph == phaseOf.end()) {
      return fallback;
    }
    return ph->second + period * periodIndex(name);
  };
  // Deadline-conditioned service: requests served with residual life still on the copy.
  // Accumulated on the same three paths J is, so a delivery counts here exactly when it
  // credits non-zero freshness there.
  uint64_t servedInTime = 0;                       // strategy accounting
  uint64_t servedInTimeGeneric = 0;                // strategy-independent accounting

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
    // Under the publication clock a request's deadline is the end of the period it arrived in
    // (R_D = T_D), where PrefaceStrategy expires its episode. A stock-NFD PIT entry outlives
    // that, so only the requests that arrived in the period the Data is delivered in can be
    // in time: they are counted here, the earlier ones having already missed their deadline.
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
    // PrefaceStrategy already plans within probeBudget; the gate is what holds the stock
    // NFD strategies, which have no notion of a slot, to the same radio.
    forwarder->setUpstreamSlotCap(radioCap, ::ndn::time::nanoseconds(slot.GetNanoSeconds()));

    // Every arrival is either a cache hit or goes on to the
    // episode machinery. hits + misses is exactly state.issued.
    forwarder->afterCsHit.connect(
      [&, slot, residualCap](const ndn::Interest& interest, const ndn::Data& data) {
        ++csHits;
        if (csRho == "estimated") {
          LuEstNote(interest.getName());
        }
        if (cachePolicy == "cfpc") {
          nfd::cs::CfpcPolicy::NoteRequest(interest.getName());
        }
        else if (cachePolicy == "pfc") {
          nfd::cs::PfcPolicy::NoteRequest(interest.getName());
        }
        // J += n_arr * residual(cacheBorn[c], t). The producer answers with the
        // Interest's own name, so the Data name is the content name cacheBorn is keyed by.
        auto born = cacheBorn.find(data.getName());
        double ageSlots = born == cacheBorn.end()
          ? 0.0
          : (Simulator::Now() - born->second).GetSeconds() / slot.GetSeconds();
        jHits += std::max(0.0, residualCap - ageSlots);
        if (ageSlots < residualCap) {
          ++servedInTime; ++servedInTimeGeneric;   // a hit is in time on both accountings
        }
      });
    forwarder->afterCsMiss.connect([&](const ndn::Interest& interest) {
      ++csMisses;
      if (!rootPrefix.isPrefixOf(interest.getName())) {
        return;   // NFD management traffic, not content -- see the note on `issued` below
      }
      if (csRho == "estimated") {
        LuEstNote(interest.getName());
      }
      if (cachePolicy == "cfpc") {
        nfd::cs::CfpcPolicy::NoteRequest(interest.getName());
      }
      else if (cachePolicy == "pfc") {
        nfd::cs::PfcPolicy::NoteRequest(interest.getName());
      }
      GenEpisode& e = genEpisodes[interest.getName()];
      if (!e.active) {
        e.active = true;
        e.start = Simulator::Now();
        e.waiting = 0;
        e.inLastPeriod = 0;
      }
      ++e.waiting;
      int64_t k = periodIndex(interest.getName());
      if (k != e.lastPeriod) {
        e.lastPeriod = k;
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
        Time origin = clockOrigin(data.getName(), it->second.start);
        double freshAgeSlots = (Simulator::Now() - origin).GetSeconds() / slot.GetSeconds();
        servedGeneric += it->second.waiting;
        delayWeightedGeneric += static_cast<double>(it->second.waiting) * ageSlots;
        if (it->second.waiting > 0) {
          delaySamplesGeneric.emplace_back(ageSlots, it->second.waiting);
        }
        // Episode clock: every request waits from the episode's opening. Publication clock:
        // only those that arrived in the delivery's own period are still within their deadline.
        uint64_t creditable = it->second.waiting;
        if (publicationClock) {
          creditable = it->second.lastPeriod == periodIndex(data.getName())
            ? it->second.inLastPeriod : 0;
        }
        jFetchGeneric += static_cast<double>(creditable)
                         * std::max(0.0, residualCap - freshAgeSlots);
        if (freshAgeSlots < residualCap) {
          servedInTimeGeneric += creditable;
        }
        cacheBorn[data.getName()] = clockOrigin(data.getName(), Simulator::Now());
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
    if (strategy != "preface") {
      // A stock NFD strategy: none of PrefaceStrategy's signals exist, and the generic
      // accounting above is the only source of served/J for this arm.
      if (preface != nullptr) {
        std::cerr << "FATAL: --strategy=" << strategy << " but PrefaceStrategy is active"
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
    // The event log the stopping analysis is checked against. One header line per producer
    // carries the parameters the strategy is given, then one line per event, timed in slots:
    //   H i d n rho phase | P i t (probe sent) | O i t a (outcome) | E i t why age waiting.
    // Periods and the confirmed state are reconstructed offline from phase and outcomes, so
    // nothing here touches the strategy's own state.
    if (!probeLogFile.empty()) {
      probeLog = std::make_shared<std::ofstream>(probeLogFile);
      auto log = probeLog;
      auto index = std::make_shared<std::map<ndn::Name, uint32_t>>();
      for (uint32_t i = 1; i <= nProducers; i++) {
        (*index)[producerNames[i]] = i;
        double pPop = popOf[i];
        *log << "H " << i << " " << dutyCycles[i] << " " << linkSuccessRates[i] << " "
             << slotDemandRate * pPop << " " << phaseSlots[i] << "\n";
      }
      auto slotsNow = [slot] { return Simulator::Now().GetSeconds() / slot.GetSeconds(); };
      preface->afterProbeSent.connect([log, index, slotsNow](const ndn::Name& name) {
        *log << "P " << (*index)[name] << " " << slotsNow() << "\n";
      });
      preface->afterProbeOutcome.connect([log, index, slotsNow](const ndn::Name& name, bool a) {
        *log << "O " << (*index)[name] << " " << slotsNow() << " " << (a ? 1 : 0) << "\n";
      });
      preface->afterEpisodeEnded.connect(
        [log, index, slotsNow](const ndn::Name& name, uint64_t waiting,
                               nfd::fw::PrefaceStrategy::EpisodeEnd why, double ageSlots,
                               double) {
          *log << "E " << (*index)[name] << " " << slotsNow() << " " << static_cast<int>(why)
               << " " << ageSlots << " " << waiting << "\n";
        });
    }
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
          if (freshAgeSlots < residualCap) {
            servedInTime += waiting;
          }
          cacheBorn[name] = clockOrigin(name, Simulator::Now());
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

  // CFPC folds its request counts into the popularity EWMAs on an interval boundary of
  // T = the catalogue's common FreshnessPeriod.
  if (cachePolicy == "pfc") {
    // Their Eq. 3 sizes the request-history queue proportionally to the catalogue; gamma is
    // the regulatory coefficient. beta/theta/eta are Table 2's tuned values at high skew.
    nfd::cs::PfcPolicy::Reset();
    nfd::cs::PfcPolicy::SetFreshnessSlots(residualCap);
    nfd::cs::PfcPolicy::SetHistoryQueue(static_cast<size_t>(pfcGamma * nProducers));
    nfd::cs::PfcPolicy::SetCoefficients(pfcBeta, pfcTheta, pfcEta);
  }

  if (cachePolicy == "cfpc") {
    nfd::cs::CfpcPolicy::Reset();
    nfd::cs::CfpcPolicy::SetFreshnessSlots(residualCap);
    Time tickEvery = MilliSeconds(static_cast<int64_t>(residualCap) * slotMs);
    for (Time t = tickEvery; t < Seconds(simSeconds); t += tickEvery) {
      Simulator::Schedule(t, &CfpcTick);
    }
  }

  if (csRho == "estimated") {
    if (cachePolicy != "lu" && cachePolicy != "calu") {
      std::cerr << "FATAL: --csRho=estimated applies to --cachePolicy=lu|calu" << std::endl;
      return 2;
    }
    g_luIntervalSlots = residualCap;
    Time tickEvery = MilliSeconds(static_cast<int64_t>(residualCap) * slotMs);
    for (Time t = tickEvery; t < Seconds(simSeconds); t += tickEvery) {
      Simulator::Schedule(t, &LuEstTick);
    }
  }
  else if (csRho != "oracle") {
    std::cerr << "FATAL: unknown --csRho=" << csRho << std::endl;
    return 2;
  }

  Simulator::Stop(Seconds(simSeconds));

  if (traces) {
    ndn::CsTracer::InstallAll("cs-trace.txt", Seconds(1));
    ndn::L3RateTracer::InstallAll("rate-trace.txt", Seconds(1));
    ndn::AppDelayTracer::InstallAll("app-delays.txt");
  }

  Simulator::Run();
  if (probeLog) {
    probeLog->flush();
  }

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
  const bool isPreface = (strategy == "preface");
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
            << " served_in_time=" << (isPreface ? servedInTime : servedInTimeGeneric)
            // SAT_D: the fraction of *issued* requests served while the copy still had
            // residual life. SAT counts a delivery whenever it arrives; this counts it only
            // if it arrived in time to be worth anything (eq. 24 credits exactly these).
            << " SATd=" << (issued ? static_cast<double>(isPreface ? servedInTime
                                                                : servedInTimeGeneric) / issued
                                   : 0.0)
            << " RToF=" << rtof
            << " J_norm=" << rtof
            << " energy_spent=" << energySpent
            << " probes_out=" << probesOut
            << " radio_deferred=" << router->GetObject<ndn::L3Protocol>()->getForwarder()->getRadioDeferred()
            << " radio_discarded=" << router->GetObject<ndn::L3Protocol>()->getForwarder()->getRadioDiscarded()
            << " served_generic=" << (csHits + servedGeneric)
            << " J_generic=" << (jHits + jFetchGeneric)
            << " pit_detached_erases=" << nfd::pit::Pit::getDetachedErases()
            << " strategy=" << strategy
            << " cache_policy=" << cachePolicy
            << " stagger=" << (stagger ? 1 : 0) << " cs_rho=" << csRho
            << " wake_schedule=" << wakeSchedule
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
