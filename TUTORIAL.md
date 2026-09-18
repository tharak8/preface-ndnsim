# PreFACE on ndnSIM — a complete guide

Everything in one place: what this simulator models, how to build it, how to run your first
simulation, how to read what it prints, what every source file does, and how the experiment
campaign turns raw runs into the figures and numbers of the manuscript.

If you only want to run one simulation and look at the output, read §1, §3 and §4.
If you want to reproduce the published results, read §8.
If you are about to change the forwarding strategy, read [`docs/CORRECTNESS.md`](docs/CORRECTNESS.md) first.

---

## Table of contents

1. [What this is](#1-what-this-is)
2. [The model in one page](#2-the-model-in-one-page)
3. [Building](#3-building)
4. [Your first simulation](#4-your-first-simulation)
5. [Reading the output](#5-reading-the-output)
6. [The full flag reference](#6-the-full-flag-reference)
7. [What every file does](#7-what-every-file-does)
8. [The experiment campaign](#8-the-experiment-campaign)
9. [From runs to figures](#9-from-runs-to-figures)
10. [Extending the simulator](#10-extending-the-simulator)
11. [Troubleshooting](#11-troubleshooting)

---

## 1. What this is

An extension to [ndnSIM](http://ndnsim.net) (NS-3-based Named Data Networking simulator)
implementing **PreFACE** — a forwarding strategy and a matching cache replacement policy for an
energy-constrained NDN edge router retrieving transient sensor data from duty-cycled, lossy
producers.

**The problem.** A battery-powered edge router has one radio and a fixed energy budget. Every
probe it sends toward a producer costs energy whether or not the producer happens to be awake to
answer. Every copy it keeps in its Content Store is a copy it does not have to fetch again — but
which grows stale. Probing and retention are two purchases from the same budget, so PreFACE prices
both against a single Lagrange multiplier on energy.

**What is new relative to stock ndnSIM.** A forwarding strategy (`PrefaceStrategy`), three Content
Store policies, two applications modelling the demand and the duty-cycled producers, a radio
energy tracer, two complete simulation scenarios, and a reproducible experiment campaign. Two
narrow changes to upstream NFD are documented in §7.

**Related documents.**

| Document | Purpose |
|---|---|
| [`docs/PreFACE.md`](docs/PreFACE.md) | Condensed reference version of this tutorial |
| [`docs/CORRECTNESS.md`](docs/CORRECTNESS.md) | The model semantics that are easy to get wrong, and how each mechanism was verified. **Read before modifying the strategy.** |
| [`docs/PAPER_RESULTS.md`](docs/PAPER_RESULTS.md) | The experiment campaign and what it found |
| `python_code/2026_Forwarding/PreFACE.tex` | The manuscript. Equation numbers cited in source comments refer to it. |

---

## 2. The model in one page

Time is divided into **slots**. In each slot, every consumer independently issues one request
with probability `gamma`, choosing content Zipf-popularly over a catalogue of `N` items, one item
per producer.

Requests for the same content aggregate into a single PIT entry — an **episode**. An episode
lives at most `T_D` slots from the arrival that opened it, `T_D` being both the content freshness
lifetime and the producer duty-cycle period.

Each producer `i` is awake for a fraction `d_i` of each period and its link succeeds with
probability `n_i` per probe. The router knows which producer serves which name (FIB reachability
is given) but not whether that producer is awake *right now*. A successful probe within a period
confirms it for the rest of that period.

**Once per slot** the router runs a single ranked pass:

1. resolve the previous slot's probe outcomes and update per-name belief;
2. expire episodes past `T_D`, and abandon any whose marginal gain has gone negative;
3. rank every pending episode by the gain

   ```
   gain = rho_c · belief · n_i · remaining  −  lambda · e_bar
   ```

4. spend the per-slot probe budget on the highest-gain survivors, in rank order.

`rho_c` is the per-slot arrival rate for content `c`, `remaining` is the number of slots left in
that episode's own window, and `lambda` is the shadow price on energy.

Two arms come out of this one rule:

- **PreFACE** — the demand-weighted rule above (`--demandWeighted=true`).
- **FRESH** — the freshness-only comparator, `rho_c` forced to 1 for every content
  (`--demandWeighted=false`).

The Content Store ranks entries in the same currency: retention utility is popularity × residual
servable freshness, optionally exponentiated by link quality, so a copy that would be expensive
to re-fetch is held longer.

### Metrics

| Symbol | Meaning |
|---|---|
| `SAT` | Satisfaction — fraction of **issued** requests served before the item expires, by fresh fetch or unexpired cached copy |
| `HR` | Hit rate — fraction served from a resident copy with no probe issued. Measures *energy avoided*, not latency avoided |
| `J` | The objective — delivered freshness per **issued** request, with unserved requests contributing zero |
| `RToF` | Delivered freshness per **served** request |

`J` is what the formulation maximises. Normalising by served requests instead would reward
abandoning hard retrievals, which a tight budget already encourages.

---

## 3. Building

### What is and is not in this repository

Two things are **not** here, and are gitignored:

1. **`ns-3/`** — a full ns-3.35 tree, with this repository's ndnSIM mounted at
   `ns-3/src/ndnSIM`. This is what `./waf` actually compiles. Multiple GB with build artifacts.
2. **`pybindgen/`** — ndnSIM's Python-bindings build dependency.

Everything else is self-contained. `NFD/` and `ndn-cxx/` were upstream git submodules; here they
are plain tracked directories, so a clone gives you the complete source.

### Steps

1. Follow [ndnSIM's install guide](http://ndnsim.net) to obtain an `ns-3/` checkout with this
   repository's ndnSIM at `ns-3/src/ndnSIM`.
2. Apply the environment patches in `ndnsim/patches/*.patch`. `ndnsim/PATCHES.md` explains what
   each one is and why it is needed — in particular the `wscript` `lr-wpan` dependency, without
   which the module fails to *link* (not compile) with missing `LrWpanNetDevice` symbols.
3. Build:

```bash
cd ns-3
./waf configure --enable-examples -d optimized
./waf build
```

Use `-d optimized` for anything longer than a smoke test — it is roughly **6× faster** than the
default debug build. At full scale a single run costs ~20 minutes of CPU, so this matters.

### The one gotcha that will cost you an afternoon

**`ns-3/src/ndnSIM/` is a separate checkout of this same source, not a symlink.** `./waf`
compiles *that* copy, not the top-level `apps/`, `NFD/`, `examples/` you edit here. There is no
automated sync.

After editing anything under those directories, copy it across before rebuilding:

```bash
cp examples/ndn-preface-simulation.cpp        ns-3/src/ndnSIM/examples/
cp NFD/daemon/fw/preface-strategy.{cpp,hpp}   ns-3/src/ndnSIM/NFD/daemon/fw/
cd ns-3 && ./waf build
```

The symptom of forgetting is silent: your edit appears to have no effect, or a stale binary keeps
running. **If a fix "isn't working", check this first.**

---

## 4. Your first simulation

```bash
BIN=ns-3/build/src/ndnSIM/examples/ns3.35-ndn-preface-simulation-optimized

$BIN --nProducers=50 --nConsumers=200 --gamma=0.05 \
     --cacheSize=10 --probeBudget=5 --lambda=1.593 --nSlots=2000
```

That is the nominal operating point at a tenth of the published horizon — about 15 seconds. It
prints one line:

```
SUMMARY issued=100087 served=51841 hits=36918 SAT=0.517926 HR=0.368857 ...
```

That `SUMMARY` line **is** the result. Everything the campaign reports is parsed from it.

### Compare the two arms

The whole paper is a comparison between the demand-weighted rule and the freshness-only one at
the same energy. Run both:

```bash
$BIN --demandWeighted=true  --lambda=1.5930 --nSlots=2000   # PreFACE
$BIN --demandWeighted=false --lambda=12.2131 --nSlots=2000  # FRESH
```

The two λ values differ because each arm is **calibrated to spend the same energy**. Comparing
energy-aware policies at a common λ is the standard error in this literature: it lets one policy
buy its advantage by spending more. Check `mean_energy_per_slot` on both lines — they should be
close. §8 explains how those λ values are obtained.

### Run against stock NFD

```bash
$BIN --strategy=best-route --nSlots=2000
$BIN --strategy=best-route --retxInitialMs=160 --nSlots=2000   # 16x suppression interval
```

`best-route`, `multicast` and `asf` run the unmodified upstream NFD strategies. Their only energy
knob is the retransmission-suppression interval, which `--retxInitialMs` sweeps.

---

## 5. Reading the output

Every field of the `SUMMARY` line:

### Service

| Field | Meaning |
|---|---|
| `issued` | Requests consumers issued. Equals Content Store hits + misses at the router. |
| `served` | Requests satisfied — hits, plus every request that PIT-aggregated behind a fetch that completed. |
| `hits` | Requests served from a resident, unexpired copy with no probe. |
| `SAT` | `served / issued`. |
| `HR` | `hits / issued`. |
| `served_generic` | The same count from the strategy-independent path. For the PreFACE arm both accountings run and **must agree** — a mismatch means the instrumentation is broken. |

### Freshness and the objective

| Field | Meaning |
|---|---|
| `J` | Unnormalised sum of delivered residual freshness over all served requests. |
| `RToF` | `J / issued` — **the objective per issued request.** Despite the name, this is the quantity the manuscript calls `J`. |
| `J_norm` | Same quantity, kept under the name the released data files use. |
| `J_generic` | Strategy-independent counterpart, for the stock NFD arms. |

> **Naming trap.** The field called `RToF` is `J/issued`, not freshness per *served* request. The
> manuscript's `RToF` (per served) is `J/served`, which is not printed — compute it if you need it.

### Delay

| Field | Meaning |
|---|---|
| `mean_delay_slots` | Request-weighted mean time from arrival to service, in slots. |
| `p50_delay_slots`, `p95_delay_slots`, `p99_delay_slots` | Weighted percentiles of the same distribution. The tail is where budgeted and persistence-based policies differ most: at matched energy PreFACE's p99 is ~5.6 slots against BestRoute's ~669. |

### Energy

| Field | Meaning |
|---|---|
| `probes` | Probes the strategy sent (each spends one budget token). |
| `probe_successes` | Probes answered within their slot. |
| `probes_out` | Interests actually forwarded, counted independently of the strategy. A cross-check on `probes`; for stock NFD arms this is the only probe count available. |
| `energy_spent` | Total radio energy charged. |
| `mean_energy_per_slot` | `energy_spent / nSlots` — **the axis every "matched energy" comparison is made on.** |

### Episode accounting

| Field | Meaning |
|---|---|
| `episodes_started` | Episodes opened (a request arriving with nothing cached and no episode pending). |
| `episodes_fetched` | Resolved by a successful probe. |
| `episodes_gave_up` | Abandoned because marginal gain went negative. |
| `episodes_expired` | Ran out their `T_D` window unserved. |

These three must sum to `episodes_started` minus whatever is still pending at the horizon. A run
where `episodes_gave_up == episodes_started` and `probes == 0` means the threshold is rejecting
everything — usually a units error (see §11).

### Provenance

| Field | Meaning |
|---|---|
| `strategy`, `cache_policy`, `wake_schedule` | Echo of the configuration, so a log line identifies its own run. |
| `pit_detached_erases` | Count of a guarded upstream NFD condition. **Should be 0.** Non-zero means the run touched a known NFD assertion path — see [`docs/CORRECTNESS.md`](docs/CORRECTNESS.md). Check it rather than assume it. |

### What is *not* used

ndnSIM's own tracers (`--traces`) are off by default and are not used for any published number:

- NFD's `CsTracer` is a stub in this release — its `Connect()` never wires up the hit/miss signal.
- `AppDelayTracer` undercounts deliveries: `ndn::Consumer` keys per-request state by sequence
  number, while `ConsumerZipfMandelbrot` reuses the *content index* as that sequence number, so
  two concurrent requests for one content from one consumer collapse into a single event.

The scenario instead reads `Forwarder::afterCsHit`/`afterCsMiss` and the strategy's own episode
signals. Enable `--traces` only for debugging; `rate-trace.txt` alone reaches 150–300 MB at full
scale.

---

## 6. The full flag reference

`--help` (via `./waf --run="ndn-preface-simulation --PrintHelp"`) lists everything. The flags that
define an operating point:

### Workload

| Flag | Default | Meaning |
|---|---|---|
| `--nProducers` | 50 | Catalogue size `N` — one content per producer |
| `--nConsumers` | 200 | Number of consumers `C` |
| `--gamma` | 0.05 | Per-consumer per-slot request probability |
| `--zipfS` | 0.8 | Zipf skew `s` over the catalogue |
| `--dutyLow` / `--dutyHigh` | 0.3 / 0.9 | Range `d_i` is drawn from |
| `--linkLow` / `--linkHigh` | 0.5 / 0.95 | Range `n_i` is drawn from |
| `--linkBimodal` | false | Draw `n_i` as two ramps meeting at the midpoint instead of uniformly |
| `--popularityLinkCorr` | — | Force popular content onto the worst links (adversarial placement) |
| `--wakeSchedule` | bernoulli | `bernoulli` \| `deterministic` \| `jittered` — how a producer picks its awake window each period |
| `--stagger` | true | Independent duty-cycle phase per producer. **Leave on**: false puts every producer in lockstep, which the model never does |

### Timing

| Flag | Default | Meaning |
|---|---|---|
| `--slotMs` | 10 | Real duration of one model slot |
| `--tdSlots` | 40 | `T_D` in slots (content lifetime = duty-cycle period) |
| `--rdSlots` | 0 | `R_D`, the residual-freshness cap credited to delivered content. 0 means "use `T_D`" |
| `--nSlots` | 20000 | Simulated horizon, in slots |

`T_D` in real time is `--tdSlots × --slotMs`. See §10 for why three separate clocks exist.

### Policy

| Flag | Default | Meaning |
|---|---|---|
| `--lambda` | 2.0 | Shadow price on energy in the threshold |
| `--probeBudget` | 5 | Probes per slot the router's single radio can afford |
| `--demandWeighted` | true | `false` gives the FRESH comparator |
| `--policy` | preface | `preface` \| `la` (learning-automata baseline) |
| `--strategy` | preface | `preface` \| `best-route` \| `multicast` \| `asf` |
| `--retxInitialMs` | — | Retransmission-suppression interval for `best-route`, in ms — its only energy knob |
| `--cachePolicy` | lru | `lru` \| `lfu` \| `cfpc` \| `lu` \| `calu` |
| `--cacheSize` | 10 | Content Store capacity `C_H` |
| `--oracleInfo` | true | Hand the strategy each producer's true `d_i`, `n_i`, `rho_c` and phase |
| `--estimated` | false | Run on the Section VII estimators instead; the phase stays known |
| `--beliefFloor` | 0 | Floor the belief (Remark 9, remedy 1) |
| `--explore` | 0 | Probability of probing an item the threshold would abandon (remedy 2) |
| `--dualStep` / `--dualTarget` | 0 | Maintain `lambda` by projected dual descent to a target energy |

### Reproducibility

| Flag | Meaning |
|---|---|
| `--worldSeed` | Seeds the **producer population** draw alone — the `(d_i, n_i, phase)` values |
| `--trafficSeed` | Seeds arrivals, link loss and duty-cycle toggles |
| `--rngRun` | ns-3's global `RngRun`. Varying this alone redraws the population *and* the traffic together |
| `--scheduler` | ns-3 event scheduler. **Leave at `map`** — see §11 |
| `--traces` | Write ndnSIM tracer files. Off by default |
| `--probeCountFile` | Dump per-producer probe counts, for the per-rank mechanism figure |

Separating `--worldSeed` from `--trafficSeed` is what makes the two kinds of error bar possible:
hold the world fixed and vary traffic to measure simulation noise; vary the world to measure
whether a result generalises beyond one population draw. This distinction matters more than it
sounds — see §8.

### Oracle information

With `--oracleInfo=true` the scenario calls `PrefaceStrategy::SetOracleInfo()` and
`PrefaceLuPolicy::SetOracleRho()` once per producer with the exact values it drew, so only the
*within-period* awake/asleep state is uncertain. This isolates the decision rule from estimation
error.

Without a registration for a name, the strategy falls back to flat globals
(`m_initialBelief = 0.7`, `m_linkEstimate = 0.8`). That is a "what if the router knows nothing"
comparison, not a stand-in for estimated parameters. For those, use `--estimated=true`, which
puts the rule on the Section VII estimators of `d_i`, `n_i` and `rho_c`; add `--beliefFloor`
and `--explore` for Remark 9's remedies, and `--dualStep`/`--dualTarget` to maintain the price
online instead of fixing it. The duty-cycle *phase* stays known even then.

### The contention scenario

`ndn-preface-contention` takes most of the same flags plus:

| Flag | Meaning |
|---|---|
| `--period` | `T_D` in **seconds** (not slots) |
| `--slotMs` | Arrival slot, separate from `T_D`. `T_D` must be a multiple |
| `--simSeconds` | Horizon in seconds |
| `--payloadSize` | Producer Data payload. **lr-wpan's MAC payload ceiling is 114 bytes** with no fragmentation |
| `--areaRadius` | Radius producers are scattered within around the router |
| `--strategy` | `preface` \| `fresh` \| `best-route` |

---

## 7. What every file does

### The forwarding strategy

**`NFD/daemon/fw/preface-strategy.{cpp,hpp}`** (812 lines) — `PrefaceStrategy`, registered as
`/localhost/nfd/strategy/preface`.

The per-slot ranked pass of §2 lives in `runSlot()`, fired once per slot interval. Key methods:

| Method | Role |
|---|---|
| `afterReceiveInterest()` | **Does no forwarding.** Only opens or joins an episode. |
| `runSlot()` | One slot of the policy: resolve outcomes, expire, rank, abandon, probe. |
| `runSlotLa()` | The learning-automata baseline's one-attempt-per-period rule. |
| `refreshPeriod()` | Rolls the belief clock over by whole duty-cycle periods. |
| `remainingSlots()` | `T_D − (t − episodeStart)`, in slots. |
| `SetOracleInfo()` | Registers one producer's true `d_i`, `n_i`, `rho_c`, phase. |

**Why `afterReceiveInterest` does not forward.** With forward-on-arrival, `rho_c` could gate the
abandon threshold but never the *priority* — a constrained budget would go to whichever content
arrived first rather than the most valuable one, and demand weighting could not express itself.
The ranking is only possible once every arrival in the slot has been seen.

The strategy is configured through its instance name rather than attributes:

```
/localhost/nfd/strategy/preface/%FD%01/probe-budget~5/lambda~1.593
    /slot-duration~10/period~400/slot-offset~4/demand-weighted~1/policy~preface
```

`appendVersion(1)` is **required** — without a version component the whole string is treated as
an unregistered strategy name and `StrategyChoiceHelper` fails *silently*, leaving best-route
active.

Emitted signals used for instrumentation: `afterRequestArrived`, `afterProbeSent`,
`afterProbeOutcome`, `afterEpisodeEnded`.

### Content Store policies

**`NFD/daemon/table/cs-policy-preface.{cpp,hpp}`** — `PrefaceLuPolicy`, registered as `preface-lu`.
Retention utility is `popularity × residualFreshness × linkWeight`. `linkWeight` defaults to 1
(plain **LU**); a scenario may call `SetLinkWeight()` to enable the channel-aware **CALU** term.
Falls back to a locally estimated EWMA of the request rate for any name with no `SetOracleRho()`
registration.

**`NFD/daemon/table/cs-policy-retention.{cpp,hpp}`** — the two conventional baselines:

- `LfuPolicy` (`preface-lfu`) — ranks residents by hits accrued *since admission*, admits
  unconditionally as LRU does. That detail is load-bearing: counting every issued request instead
  would hand the baseline a global popularity oracle and make it a much stronger, different rule.
- `CfpcPolicy` (`preface-cfpc`) — Amadeo et al.'s "Caching Fresh and Popular Contents": EWMA
  popularity against an EWMA of the mean request count, a freshness gate against an EWMA of the
  mean freshness period, probabilistic admission for short-lived items, LRU replacement.

Policies are selected by `--cachePolicy`; `helper/ndn-stack-helper.cpp` maps the names
`nfd::cs::preface-lu`, `preface-lfu`, `preface-cfpc` to the classes.

### Applications

**`apps/ndn-producer-duty-cycle.{cpp,hpp}`** — `DutyCycleProducer`. Reachable only while awake.

| Attribute | Role |
|---|---|
| `DutyCycle` | `d_i`, long-run availability |
| `Period` | `T_D` |
| `PhaseOffset` | Offset of this producer's boundaries from t=0. **Must match** the phase handed to `SetOracleInfo()` |
| `WakeSchedule` | `BERNOULLI` \| `DETERMINISTIC` \| `JITTERED` |
| `LinkSuccessRate` | `n_i`, an imposed Bernoulli drop on each arriving Interest |

All three schedules hold long-run availability at `d_i` and change only *whether* "off for this
whole period" is a state the world has.

**`apps/ndn-consumer-zipf-bernoulli.{cpp,hpp}`** — `ConsumerZipfBernoulli`. Each slot, one
Bernoulli(`SlotProbability`) coin; on heads, draw content Zipf-popularly. Two details matter:

- **Sets `MustBeFresh`** on every Interest. Without it, NFD's Content Store keeps serving an
  *expired* Data indefinitely once resident, silently inflating SAT and HR.
- **Consumer retransmission is off by default.** `ndn::Consumer::SendPacket()` drains its retry
  queue *before* drawing new demand, so a backlog would distort the arrival process. The router
  owns retries instead: a pending episode is re-ranked and re-probed every slot until it fetches,
  gives up, or expires.

### Instrumentation

**`utils/energy-tracer.{cpp,hpp}`** — `EnergyTracer`. ns-3's lr-wpan module has no first-class
energy model, so this hooks `LrWpanPhy`'s `TrxStateValue` trace and integrates
time-in-state × current × voltage directly. Used by the contention scenario.

### Scenarios

**`examples/ndn-preface-simulation.cpp`** (793 lines) — the main scenario. A star: one router, `N`
producer leaves, `C` consumer leaves, point-to-point links with a per-producer `RateErrorModel`
so one probe is one Bernoulli(`n_i`) trial. Draws the producer population, wires oracle
information, installs the strategy on the **router only**, runs, and prints `SUMMARY`.

**`examples/ndn-preface-contention.cpp`** (622 lines) — the same model with the router and all
producers on one shared IEEE 802.15.4 (lr-wpan) PAN, so CSMA-CA contention, backoff and
collisions are simulated rather than assumed away. Consumers stay on point-to-point links behind
the router. Per-producer `n_i` is still imposed on top, so contention is the *only* new physics.

### Changes to upstream NFD

Two, both narrow:

- **`NFD/daemon/fw/best-route-strategy.cpp` accepts `retx-initial~` / `retx-max~`.** Upstream
  rejects every parameter and fixes the suppression interval. That interval is BestRoute's only
  energy knob, and the evaluation sweeps it. An instance named *without* parameters is
  byte-for-byte upstream behaviour, so the "as deployed" operating points still measure stock NFD.
- **`NFD/daemon/table/pit.cpp` tolerates a double erase instead of asserting**, and counts how
  often. Reported as `pit_detached_erases`. The assertion is reachable in *stock* NFD under this
  workload — see [`docs/CORRECTNESS.md`](docs/CORRECTNESS.md) for the trigger and the evidence
  that the guard is not load-bearing for any headline number.

Everything else under `NFD/`, `ndn-cxx/` and `ns-3/` is upstream.

---

## 8. The experiment campaign

Everything under `results/paper/`. The campaign produced **6679 runs** with 8 failures, all of
them the documented PIT assertion, all recorded and excluded rather than averaged over.

### Two protocol rules

**1. One population, ten traffic seeds — except where a *shape* is being measured.**

A sweep draws the producer population once (`--worldSeed` fixed) and varies only
`--trafficSeed`, so its error bars are over traffic realisations. This is why σ-counts above 100
sit next to differences of a few points: they measure simulation noise, not the sampling error
the claim generalises over.

Where a claim is about a *level* or a per-rank *shape*, the experiment runs over many
populations instead. This is not stylistic: which contents clear the threshold at a tight budget
is fixed by the population's own `(d_i, n_i)` draw and is **byte-identical across traffic
seeds**, so no amount of traffic averaging smooths a per-rank curve.

**2. Every comparison at matched realised energy.** Each policy's λ is bisected to the same
measured energy at every swept point. Comparing at a common λ instead would let a policy buy its
advantage by spending more.

### The scripts

**Configuration**

| File | Role |
|---|---|
| `spec.py` | The sweep grids, arms and λ protocol behind each figure. X grids match the released data files exactly — a sweep that misses one X leaves a stale point inside an otherwise-regenerated curve. |
| `harness.py` | Shared plumbing: binary resolution, the base configuration (N=50, C=200, γ=0.05, s=0.8, T_D=40, 20000 slots), the fixed λ values, seed lists, and `run_sim()`. |

**Runners** — each writes one row per run, long format, and is **resumable**: re-running skips
any `(figure, X, arm, seed)` that already succeeded.

| File | Produces | What it sweeps |
|---|---|---|
| `calibrate.py` | `lambda.json` | Bisects λ to a target realised energy. Runs at a short horizon (4000 slots) because λ\* is a property of the threshold, not the run length — a shortcut `verify.py` checks rather than assumes. |
| `run_grid.py` | `runs.csv` | The main sweeps: energy budget, catalogue size, cache capacity (LU and LRU), skew, demand rate, and the per-rank mechanism figure. |
| `run_curves.py` | `curves_runs.csv` | The energy frontier: PreFACE's λ swept against BestRoute's suppression interval, plus the stock NFD strategies at their defaults. |
| `run_caching.py` | `caching_runs.csv` | The five retention rules at matched energy, λ recalibrated per rule per point. Four figures across two reuse horizons and two skews. |
| `run_worlds.py` | `worlds_runs.csv` | Paired PreFACE−FRESH differences over 20 independent producer populations, at the nominal point and at both bracketing points of every crossing. |
| `run_contention.py` | `contention/contention_runs.csv` | The shared-medium campaign: a λ grid × 3 arms × 5 seeds on the lr-wpan scenario. |
| `run_wake.py` | `wake/wake_runs.csv` | Deterministic and phase-jittered wake schedules against the Bernoulli baseline, at matched energy. |
| `run_all.sh` | — | The whole campaign in cost order, each stage preceded by a one-run smoke test. |

**Verification** — `verify.py`, run before any number reaches the manuscript:

1. **Coverage** — every X in the released data files has runs behind it, for both arms and all seeds.
2. **Failed runs** — any non-zero return code is reported, never averaged over.
3. **Realised energy** — calibrated arms actually land on the target the figure claims they are matched at.
4. **The calibration shortcut** (`--full-lambda`) — recalibrates one point at the full horizon and requires agreement with the short-horizon λ\*.

`test_runners.py` is a smoke test for the runners themselves.

**Analysis** — `analyze_referee.py` aggregates the contention, wake and delay-percentile
campaigns and prints a block per campaign. Nothing is written until the numbers are checked by
hand.

### Cost

Roughly 20 minutes of CPU per run at full scale, growing faster than linearly in the horizon
(7 s at 1000 slots, 51 s at 4000, ~1300 s at 20000) with flat memory. The campaign totals
several hundred core-hours. Budget for it; do not try to tune it away (§11).

---

## 9. From runs to figures

```
scenario SUMMARY line
        │
        ├─ run_grid.py / run_curves.py / run_caching.py / run_worlds.py …
        ▼
results/paper/*.csv                    ← one row per run, long format, resume state
        │
        ├─ make_paper_csvs.py           ← the arm-vs-arm sweeps
        ├─ make_curves_caching.py       ← the frontier and the retention suite
        ▼
python_code/2026_Forwarding/data/*.csv  ← the plotted series, + PROVENANCE.json
        │
        ├─ tools/inline_data.py
        ▼
python_code/2026_Forwarding/results/preface-data.tex   ← inlined pgfplots tables
        │
        ▼
    figures in PreFACE.tex
```

Prose numbers travel a **parallel** path, and this is the part most likely to go wrong:

```
results/paper/*.csv
        ├─ make_numbers.py          → results/preface-numbers.tex   (192 macros)
        ├─ make_worlds_table.py     → results/preface-worlds.tex    (the population table)
        ├─ make_nfd_table.py        → results/preface-nfd.tex       (the NFD comparison)
        ├─ make_wake_numbers.py     → results/preface-wake.tex
        └─ make_referee_numbers.py  → results/preface-referee.tex   (contention + delay tails)
```

**Why the macros exist.** The manuscript quotes roughly a hundred numbers as literal prose. They
are not in the figure data path, so regenerating a figure would otherwise leave the sentence
beside it stating the *old* value — the single most likely way for the paper to end up
contradicting itself. Every such number is emitted as a `\prefaceN...` macro instead, so text and
figures move together.

> **Rule:** never type a result number into the `.tex`. If no macro exists for a quantity you
> need, add it to `make_numbers.py` and regenerate. An audit of this manuscript found six stale
> numbers, every one of them a literal that no generator owned.

`data/PROVENANCE.json` records, per file, which columns are simulator output. Files also carry
series this simulator does not produce — closed-form analytical curves, and the online-estimator
results — and those are labelled in the manuscript rather than silently mixed in.

### Regenerating everything

```bash
cd results/paper
python3 calibrate.py cache mcrank                              # → lambda.json
python3 run_grid.py energy producers cache mcrank --workers 28 # → runs.csv (resumable)
python3 verify.py                                              # protocol checks
python3 make_paper_csvs.py --dry-run                           # inspect, then without --dry-run
python3 make_curves_caching.py
python3 make_numbers.py && python3 make_worlds_table.py && python3 make_nfd_table.py

cd ../../python_code/2026_Forwarding
rm -f figures/PreFACE-figure*.pdf      # tikzexternalize caches silently — see §11
python3 tools/inline_data.py
pdflatex -shell-escape -interaction=nonstopmode PreFACE.tex   # twice
```

Check the log for zero `Undefined control sequence`, zero `Overfull \hbox`, and zero
`LaTeX Warning: Reference`.

From scratch: `test_runners.py`, then `run_all.sh`, then the generators above.

---

## 10. Extending the simulator

### The three clocks

`PrefaceStrategy` tracks three independent clocks. Conflating any two is a real bug that produces
plausible-looking output:

| Clock | Field | Role |
|---|---|---|
| **Slot** | `m_slotInterval` | Once per slot, `runSlot()` performs the ranked pass |
| **Duty-cycle period** | `m_dutyPeriod` (`T_D`) | Belief resets to the prior; a confirmed producer's free ride ends. Phase-locked to that producer's own toggle schedule |
| **Episode** | `episodeStart` | `remaining = T_D − (t − episodeStart)`, measured from the arrival that opened the episode — **not** from the period boundary |

Using the period start for `remaining` gives a request arriving late in a period `remaining ≈ 0`,
so it is abandoned on arrival — turning "probe while the request is fresh" into a hard periodic
gate that shuts off most of every period for every content at once.

`slot-offset~` controls how far into each slot `runSlot()` fires (default: 2/5 of a slot). It
must be late enough that the slot's arrivals have crossed the consumer link, and early enough
that a probe's round trip lands inside the same slot.

### Units

The gain multiplies a **per-slot** arrival rate by a residual freshness measured in **slots**.
Both factors must be in slot units. A per-second `rho` inflates the demand term by
`1/slotSeconds` — 100× at the default 10 ms slot — and makes any calibrated λ gate nothing.

### Adding a Content Store policy

1. Implement it beside `cs-policy-retention.{cpp,hpp}`, following `PrefaceLuPolicy`'s structure.
2. Give it a `POLICY_NAME` and `NFD_REGISTER_CS_POLICY`.
3. Register the name in `helper/ndn-stack-helper.cpp`'s `m_csPolicies` map.
4. Add it to `--cachePolicy`'s accepted values in the scenario.
5. Add it to `RULES` in `run_caching.py`.

### Adding a sweep

1. Add a `FIGURES` entry in `spec.py` with its X grid, arms and λ protocol.
2. Add the output file mapping in `make_paper_csvs.py`'s `TARGETS`.
3. Run `calibrate.py` first if the entry uses `lam="calibrated"`.
4. Run `verify.py` before believing anything.

### Before you change the strategy

Read [`docs/CORRECTNESS.md`](docs/CORRECTNESS.md). It lists ten semantics traps that were real
defects — each one silent, each one guarded now, each one easy to remove by accident.

---

## 11. Troubleshooting

**My edit had no effect.** You edited the top-level source; `./waf` compiles
`ns-3/src/ndnSIM/`. Copy the file across. This is the single most common problem — see §3.

**`StrategyChoiceHelper` silently did nothing and best-route stayed active.** The strategy name
needs `appendVersion(1)`. Without a version component, `parseInstanceName()` cannot locate the
parameters and treats the whole string as an unregistered name.

**Everything delivers zero / `episodes_gave_up == episodes_started` with `probes == 0`.** A units
error. Either the gain is being computed in seconds rather than slots, or `rho` is per second
rather than per slot, or `T_D` collapsed to one slot because `period~` was not passed alongside
`slot-duration~`.

**`bad_weak_ptr` crash.** `StrategyChoiceHelper::InstallAll()` put the strategy on the producers
too, where the only nexthop for a name is that node's own local app face. Probing it makes
`AppLinkService::doSendInterest` call `shared_from_this()` on a stack-allocated Interest. Use
`Install(router, ...)`.

**`Assertion failed: (nte != nullptr) ... pit.cpp`.** Known, guarded, counted as
`pit_detached_erases`. It is reachable in stock NFD with a non-empty Content Store under this
workload. See [`docs/CORRECTNESS.md`](docs/CORRECTNESS.md).

**Satisfaction looks too high with a large cache.** Consumers are not setting `MustBeFresh`, so
expired copies are still being served.

**A figure came out blank, or plotting a completely different scale.** `tikzexternalize` silently
reuses cached plots. Delete `python_code/2026_Forwarding/figures/PreFACE-figure*.pdf` and
rebuild with `-shell-escape`. Separately, check for stale `ymin`/`ymax` in the axis options —
limits from an older data generation render an empty axis without any error.

**A number in the text disagrees with the figure beside it.** Someone typed a literal instead of
using a macro. See §9.

**Can I make it faster by changing the event scheduler?** No. Profiling shows most time in ns-3's
`Scheduler::Insert`, because ndn-cxx's scheduler shim reschedules its next-deadline event on
every event it runs. Swapping schedulers looks like free speed and is not: at 4000 slots, `heap`
runs 13% faster but **returns different numbers** (SAT 0.5190 against `map`'s 0.5267), and
`calendar` is far slower. `--scheduler` exists to record this. Leave it at `map`, which is what
every published result was produced under.

**Killing a campaign left simulations running.** `ProcessPoolExecutor` workers get reparented to
`launchd`/`init` and keep spawning runs. Kill them by PID.

---

## Provenance and licensing

Base simulator: [ndnSIM](http://ndnsim.net), [NFD](http://named-data.net/doc/NFD/) and
[ndn-cxx](http://named-data.net/doc/ndn-cxx/). See `README.md`, `AUTHORS.rst` and `COPYING.md`
for upstream attribution and licensing. The PreFACE additions documented here are this tree's own
contribution, layered on top.
