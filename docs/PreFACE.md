# PreFACE for ndnSIM

An ndnSIM/NFD extension implementing **PreFACE**: an energy-budgeted,
demand-weighted, threshold-probing forwarding strategy for an NDN router retrieving transient
sensor data from duty-cycled, lossy producers, together with a matching
popularity x residual-freshness Content Store replacement policy.

The problem it addresses: a battery-powered edge router has one radio and a fixed energy
budget. Every probe it sends toward a producer costs energy whether or not the producer is
awake to answer, and every cached copy it holds is a copy it does not have to fetch again but
which grows stale. Probing and retention are two purchases from one budget, so this extension
prices both against a single Lagrange multiplier on energy.

- **The design in full**: the manuscript at `python_code/2026_Forwarding/PreFACE.tex`
  (short form) and `PreFACE_long.tex` (long form). Equation numbers cited in the source comments refer
  to the short form.
- **Correctness notes**: [`docs/CORRECTNESS.md`](CORRECTNESS.md) — the model semantics that are
  easy to get wrong, the component-level checks each mechanism was verified against, and the
  one upstream NFD assertion this tree guards.
- **Experiments**: [`docs/PAPER_RESULTS.md`](PAPER_RESULTS.md) — the campaign that produces
  every figure and table in the manuscript.

## The model in one page

Time is divided into **slots**. In each slot every consumer independently requests one content
with probability `gamma`, choosing it Zipf-popularly over a catalogue of `N` contents, one per
producer. Requests for the same content aggregate into a single PIT entry — an **episode** —
and an episode lives at most `T_D` slots from the arrival that opened it, `T_D` being both the
content freshness lifetime and the producer duty-cycle period.

Each producer `i` is awake for a fraction `d_i` of each period, drawn once per period, and its
link succeeds with probability `n_i` per probe. The router knows which producer serves which
name (FIB reachability is given) but not whether that producer is awake right now; a successful
probe within a period confirms it for the remainder of that period.

Once per slot the router runs a single ranked pass:

1. resolve the previous slot's probe outcomes and update per-name belief;
2. expire episodes past `T_D`, and abandon any whose marginal gain has gone negative;
3. rank every pending episode by the gain
   `rho_c * belief * n_i * remaining - lambda * e_bar`;
4. spend the per-slot probe budget on the highest-gain survivors, in rank order.

`rho_c` is the per-slot arrival rate for content `c`, `remaining` is the slots left in the
episode's own window, and `lambda` is the shadow price on energy. Setting `rho_c = 1` for every
content gives the freshness-only comparator the manuscript calls FRESH; a demand-weighted
`rho_c` gives PreFACE.

The Content Store ranks entries by the same currency: an entry's retention utility is its
popularity times its residual servable freshness, optionally exponentiated by link quality
(`alpha`), so that a copy which would be expensive to re-fetch is held longer.

## What this tree adds to ndnSIM

| File | What it is |
|---|---|
| `NFD/daemon/fw/preface-strategy.{cpp,hpp}` | `PrefaceStrategy` — the forwarding strategy: the per-slot ranked pass above |
| `NFD/daemon/table/cs-policy-preface.{cpp,hpp}` | `PrefaceLuPolicy` — retention by popularity x residual freshness (`lu`), optionally link-aware (`calu`) |
| `NFD/daemon/table/cs-policy-retention.{cpp,hpp}` | `LfuPolicy`, `CfpcPolicy` — the conventional retention rules the above is compared against |
| `apps/ndn-producer-duty-cycle.{cpp,hpp}` | `DutyCycleProducer` — a producer reachable only while awake, on a Bernoulli, deterministic or phase-jittered schedule |
| `apps/ndn-consumer-zipf-bernoulli.{cpp,hpp}` | `ConsumerZipfBernoulli` — Zipf-popular, slotted-Bernoulli demand |
| `utils/energy-tracer.{cpp,hpp}` | Attributes router and producer radio energy to answered vs. unanswered probes |
| `examples/ndn-preface-simulation.cpp` | Point-to-point scenario: 1 router, N producers, C consumers |
| `examples/ndn-preface-contention.cpp` | Same model over a shared IEEE 802.15.4 (lr-wpan) medium, so contention is simulated rather than assumed away |
| `results/paper/` | The experiment campaign — see [`docs/PAPER_RESULTS.md`](PAPER_RESULTS.md) |
| `results/`, `ndnsim/PATCHES.md` | Experiment outputs, and a record of local patches to the build environment |

### Changes to upstream NFD

Two, both narrow, both needed to measure something the stock code cannot express:

- **`NFD/daemon/fw/best-route-strategy.cpp` accepts `retx-initial~` / `retx-max~`.** Upstream
  rejects every parameter and fixes the retransmission-suppression interval. That interval is
  BestRoute's only energy knob — with requests for one content aggregating into a single PIT
  entry, it decides how often an unsatisfied entry is forwarded again — and the evaluation
  sweeps it. An instance named without parameters is byte-for-byte the upstream behaviour, so
  the "as deployed" operating points still measure stock NFD.
- **`NFD/daemon/table/pit.cpp` tolerates a double erase instead of asserting**, and counts how
  often it happens. Every scenario reports the count on its `SUMMARY` line as
  `pit_detached_erases`. See [`docs/CORRECTNESS.md`](CORRECTNESS.md) for why the guard exists
  and when the counter is non-zero — check it rather than assume it.

Everything else in the tree (`NFD/`, `ndn-cxx/`, `ns-3/`) is upstream ndnSIM/NFD/ndn-cxx with
the changes above layered on top. `NFD` and `ndn-cxx` were originally git submodules pinned to
`named-data-ndnSIM`'s upstream repos; they are plain tracked directories here instead, so this
repository is self-contained.

## Build

Two things are **not** in this repository (and are gitignored):

1. **`ns-3/`** — a full ns-3.35 tree with ndnSIM as an `ns-3/src/ndnSIM` module. This is what
   `./waf` actually compiles.
2. **`pybindgen/`** — ndnSIM's Python-bindings build dependency.

Follow [ndnSIM's install guide](http://ndnsim.net) to get an `ns-3/` checkout with this
repository's ndnSIM sitting at `ns-3/src/ndnSIM`, then apply `ndnsim/patches/*.patch` (see
`ndnsim/PATCHES.md` for what each one is and why) together with the `wscript` `lr-wpan`
dependency it documents, and run:

```
cd ns-3
./waf configure --enable-examples -d optimized
./waf build
```

Use `-d optimized` for anything longer than a smoke test; it is roughly 6x faster than the
default debug build.

### The important gotcha: two copies, no automated sync

**`ns-3/src/ndnSIM/` is a separate checkout of this same source, not a symlink.** `./waf`
compiles *that* copy, not the top-level `apps/`, `NFD/`, `examples/` you edit here. There is no
automated sync — after editing anything under those directories, copy it across before
rebuilding:

```
cp examples/ndn-preface-simulation.cpp ns-3/src/ndnSIM/examples/
cp NFD/daemon/fw/preface-strategy.{cpp,hpp} ns-3/src/ndnSIM/NFD/daemon/fw/
cd ns-3 && ./waf build
```

The symptom of forgetting is silent: your edit appears to have no effect, or a stale binary
keeps running. If a fix "isn't working", check this first.

## Running a scenario

```
BIN=ns-3/build/src/ndnSIM/examples/ns3.35-ndn-preface-simulation-optimized
$BIN --nProducers=50 --nConsumers=200 --gamma=0.05 --cacheSize=10 \
     --probeBudget=5 --lambda=1.593
```

Each run prints one `SUMMARY` line: issued, served, hits, `SAT`, `HR`, `J`, `RToF`, energy
spent, probes, mean and percentile delay, and `pit_detached_erases`. That line is the result;
the ns-3 tracers are not used (see Known limitations).

`--help` (via `./waf --run="ndn-preface-simulation --PrintHelp"`) lists every flag. The ones
that define an operating point:

| Flag | Meaning |
|---|---|
| `--nProducers` | catalogue size `N` — one content per producer |
| `--nConsumers` | number of consumers `C` |
| `--gamma` | per-consumer per-slot request probability |
| `--zipfS` | Zipf skew `s` over the catalogue |
| `--cacheSize` | router Content Store capacity `C_H` |
| `--probeBudget` | probes per slot the router's single radio can afford |
| `--lambda` | shadow price on energy in the forwarding threshold |
| `--slotMs` / `--tdSlots` | slot duration in ms, and `T_D` in slots — see "Slots and periods" |
| `--nSlots` | simulated horizon, in slots |
| `--rdSlots` | `R_D`, the residual-freshness cap credited to delivered content (0 = `T_D`) |
| `--dutyLow` / `--dutyHigh` | range the per-producer duty cycle `d_i` is drawn from |
| `--linkLow` / `--linkHigh` | range the per-producer link quality `n_i` is drawn from |
| `--linkBimodal` | draw `n_i` as two ramps meeting at the midpoint instead of uniformly |
| `--demandWeighted=false` | force the demand term to 1 — the FRESH comparator |
| `--policy=preface\|la` | the threshold rule, or the learning-automata baseline |
| `--strategy=preface\|best-route\|multicast\|asf` | stock NFD strategies as deployed baselines |
| `--cachePolicy=lru\|lfu\|cfpc\|lu\|calu` | Content Store replacement rule; default `lru` |
| `--wakeSchedule=bernoulli\|deterministic\|jittered` | how producers choose their awake window each period |
| `--stagger` | independent duty-cycle phase per producer (default true) |
| `--oracleInfo` | hand the strategy the true per-producer `d_i`/`n_i`/`rho_c`/phase |
| `--worldSeed` / `--trafficSeed` | seed the producer population and the traffic independently |
| `--retransmission` | let consumers retransmit; off by default, the router owns retries |
| `--traces` | write `cs-trace.txt` / `rate-trace.txt` / `app-delays.txt`; off by default |

**`rho` is per slot, not per second.** The demand term is an arrival rate per *slot*, and the
strategy multiplies it by a residual freshness measured in slots. Feeding it a per-second rate
inflates the demand term by `1/slotSeconds` — 100x at the default 10 ms slot — and makes any
calibrated `lambda` gate essentially nothing.

### Slots and periods

The model is slotted; ndnSIM is continuous-time, so a slot needs a real duration. `--slotMs`
(default 10 ms) gives it one, and `T_D` in real time is `--tdSlots * --slotMs`.

`PrefaceStrategy` tracks **three** clocks:

- **The slot** (`m_slotInterval`). Once per slot `runSlot()` performs the ranked pass: resolve
  outcomes, expire and abandon, rank by gain, spend the budget in rank order.
- **The duty-cycle period** (`m_dutyPeriod`, i.e. `T_D`). Belief resets to the prior and a
  confirmed producer's free ride ends, phase-locked per producer to that producer's own toggle
  schedule.
- **The episode** (`episodeStart`). `remaining` in the gain is `T_D - (t - episodeStart)`,
  measured from the arrival that opened the episode, *not* from the period boundary. These two
  are independent; conflating them collapses the window (see
  [`docs/CORRECTNESS.md`](CORRECTNESS.md)).

`slot-offset~` says how far into each slot `runSlot()` fires (default 2/5 of a slot). It must be
late enough that the slot's arrivals have crossed the consumer link and early enough that a
probe's round trip lands inside the same slot, so an outcome resolves within its own slot.

Passing `slot-duration~` without `period~` collapses `T_D` to one slot. Always pass both.

Note the consequence of the ranked per-slot pass: **`afterReceiveInterest()` does no
forwarding.** It only opens or joins an episode. Forwarding on arrival would let `rho_c` gate
the abandon threshold but never the *priority*, so a constrained probe budget would go to
whichever content arrived first rather than to the most valuable one — and demand weighting,
the mechanism the whole design rests on, could not express itself.

### Oracle information

With `--oracleInfo=true` (the default) the scenario calls `PrefaceStrategy::SetOracleInfo()` and
`PrefaceLuPolicy::SetOracleRho()` once per producer with the exact `d_i`, `n_i`, `rho_c` and
phase it drew, so only the within-period awake/asleep state is uncertain. This isolates the
decision rule from estimation error.

Without a registration for a name the strategy falls back to flat globals
(`m_initialBelief=0.7`, `m_linkEstimate=0.8`). That is a "what if the router knows nothing"
comparison only, not a stand-in for estimated parameters.

## Known limitations

- **The duty-cycle phase is never estimated.** `--estimated` puts the rule on its own
  estimates of `d`, `n` and `rho` (Section VII), with Remark 9's remedies behind
  `--beliefFloor` and `--explore` and the price maintained by `--dualStep`/`--dualTarget`. The
  period *boundary* stays oracle-known either way: the router anchors its belief clock on it,
  and Section VII does not estimate it. So "self-configuring" here means the parameters, not
  the clock.
- **ndnSIM's tracers do not measure what the scenario measures**, so results do not use them.
  NFD's `CsTracer` is a stub in this release (`Connect()` never wires up the hit/miss signal),
  and `AppDelayTracer` undercounts deliveries: `ndn::Consumer` keys per-request state by
  sequence number in an `ordered_unique` index while `ConsumerZipfMandelbrot` reuses the
  *content index* as that sequence number, so two concurrent requests for one content from one
  consumer collapse into a single `FullDelay` event. The scenario instead reads
  `Forwarder::afterCsHit` / `afterCsMiss` and the strategy's own episode signals. Tracers remain
  available behind `--traces`, off by default (`rate-trace.txt` alone is 150-300 MB at full
  scale).
- **The Content Store has no active expiry.** A copy whose residual freshness has run out stays
  resident until something evicts it, and is merely unservable in the meantime (consumers set
  `MustBeFresh`). This costs the frequency- and popularity-ranked rules more than it costs LRU,
  which demotes an unused stale copy on its own. The direction of the bias is measured in
  [`docs/PAPER_RESULTS.md`](PAPER_RESULTS.md); it affects the conventional baselines rather than
  the rule under test.
- **`results/csv/*` and `results/plots/*` predate the oracle-information path** and do not
  reflect the current strategy. They are kept for the historical record, not as current results;
  see `results/README.md`.

## Provenance

Base simulator: [ndnSIM](http://ndnsim.net) (an NS-3-based NDN simulator),
[NFD](http://named-data.net/doc/NFD/) and [ndn-cxx](http://named-data.net/doc/ndn-cxx/) — see
the top-level `README.md`, `AUTHORS.rst` and `COPYING.md` for upstream attribution and
licensing. The PreFACE additions documented here are this tree's own contribution,
layered on top.
