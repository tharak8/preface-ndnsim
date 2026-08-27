# MACLaRN / PACER on ndnSIM

This fork of ndnSIM adds an ndnSIM/NFD port of **PACER** ("MACLaRN"): an energy-budgeted,
demand-weighted threshold-probing forwarding strategy for NDN routers talking to duty-cycled,
lossy producers, plus a matching popularity x residual-freshness Content Store replacement
policy. It exists to check a Python discrete-event reference model against a real packet-level
NDN simulator, and to reproduce that model's figures from actual ndnSIM runs.

- **The paper**: `python_code/2026_Forwarding/pacer_short.tex` (short) /
  `pacer.tex` (full).
- **The reference simulator this ports**: `python_code/2026_Forwarding/pacer/engine.py`
  (`world.py`, `config.py`, `estimators.py`, `analytical.py` alongside it). This is the
  authoritative model — **not** `python_code/MACLaRN_forwarding.ipynb` / `python_code/sim.py`,
  an earlier, simpler draft that predates it. Every file below says so in its own header
  comment; if you're cross-checking a formula, check it against `pacer/engine.py`.
- **Validation**: [`docs/VALIDATION.md`](VALIDATION.md) — a reduced-scale ndnSIM-vs-Python
  comparison across the paper's 4 tractable figures, including a real bug (§Known limitations)
  the validation itself caught and fixed.

## What's new here vs. stock ndnSIM

| File | What it is |
|---|---|
| `NFD/daemon/fw/maclarn-strategy.{cpp,hpp}` | `MaclarnStrategy` — the forwarding strategy (Eqs. 2, 6-8 of the paper) |
| `NFD/daemon/table/cs-policy-maclarn.{cpp,hpp}` | `MaclarnLuPolicy` — the cache policy (Eqs. 11-12, 18) |
| `apps/ndn-producer-duty-cycle.{cpp,hpp}` | `DutyCycleProducer` — a producer that's only reachable while "on" (Assumption 2) |
| `apps/ndn-consumer-zipf-bernoulli.{cpp,hpp}` | `ConsumerZipfBernoulli` — Zipf-popular, slotted-Bernoulli demand (Eqs. 1-4) |
| `utils/energy-tracer.{cpp,hpp}` | Attributes router/producer radio energy to answered vs. unanswered probes |
| `examples/ndn-maclarn-simulation.cpp` | Point-to-point scenario: 1 router, N producers, C consumers |
| `examples/ndn-maclarn-contention.cpp` | Same model, but router+producers share a real IEEE 802.15.4 (lr-wpan) medium — contention is real physics, not point-to-point-assumed-away |
| `python_code/` | The Python reference model + paper source (not part of ndnSIM proper; kept alongside so the two can be diffed/run side by side) |
| `results/`, `ndnsim/PATCHES.md` | Experiment outputs and a record of local patches to the build environment (see below) |

Everything else in the tree (`NFD/`, `ndn-cxx/`, `ns-3/`) is upstream ndnSIM/NFD/ndn-cxx, with
the changes above layered on top. `NFD` and `ndn-cxx` were originally git submodules pinned to
`named-data-ndnSIM`'s upstream repos; they're plain tracked directories here instead, so this
one repo is self-contained (clone it, you have everything except the two things below).

## Build

Two things are **not** in this repository (and are gitignored):

1. **`ns-3/`** — a full ns-3.35 fork with ndnSIM as an `ns-3/src/ndnSIM` module. This is what
   `./waf` actually compiles.
2. **`pybindgen/`** — ndnSIM's Python-bindings-generator build dependency.

Follow [ndnSIM's own install guide](http://ndnsim.net) to get an `ns-3/` checkout with this
repo's ndnSIM sitting at `ns-3/src/ndnSIM`, then apply `ndnsim/patches/*.patch` (see
`ndnsim/PATCHES.md` for what each one is and why) and the `wscript` `lr-wpan` dependency it
documents, and run:

```
cd ns-3
./waf configure --enable-examples
./waf build
```

### The important gotcha: two copies, no automated sync

**`ns-3/src/ndnSIM/` is a separate checkout of this same source, not a symlink.** `./waf`
compiles *that* copy, not the top-level `apps/`, `NFD/`, `examples/`, etc. you edit in this
repo. There is no automated sync — after editing anything under those top-level directories,
copy it into the matching path under `ns-3/src/ndnSIM/` before rebuilding, e.g.:

```
cp examples/ndn-maclarn-simulation.cpp ns-3/src/ndnSIM/examples/
cp NFD/daemon/fw/maclarn-strategy.{cpp,hpp} ns-3/src/ndnSIM/NFD/daemon/fw/
cd ns-3 && ./waf build
```

The symptom of forgetting this is silent: your edit appears to have no effect, or a stale
binary keeps running. If a fix "isn't working," check this first.

## Running a scenario

```
BIN=ns-3/build/src/ndnSIM/examples/ns3.35-ndn-maclarn-simulation-debug
$BIN --nProducers=50 --nConsumers=200 --gamma=0.05 --cacheSize=10 --probeBudget=5 --lambda=1.593
```

`--help` (via `./waf --run="ndn-maclarn-simulation --PrintHelp"`) lists every flag; the ones
that matter for matching a `pacer/config.py` `SimConfig`:

| ndnSIM flag | `SimConfig` field | Notes |
|---|---|---|
| `--nProducers` | `N` | catalogue size |
| `--nConsumers` | `C` | |
| `--gamma` | `GAMMA` | per-consumer per-slot request probability |
| `--zipfS` | `S` | |
| `--cacheSize` | `C_H` | |
| `--probeBudget` | `B / C_ENERGY` | with `C_ENERGY=1` (the only value implemented), probeBudget = B |
| `--lambda` | `LAM` | **not directly comparable across simulators without care — see below** |
| `--slotMs` / `--tdSlots` | (defines `T_D` in real time) | `T_D` (real) = `tdSlots * slotMs`; see "Slot/period mapping" |
| `--nSlots` | `T_SLOTS` | simulated horizon, in slots |
| `--demandWeighted=false` | `use_rho_weight=False` (FRESH) | `--demandWeighted=true` is oracle-PACER |
| `--oracleInfo=false` | (no equivalent — see below) | reproduces this file's pre-fix flat-globals fallback, for comparison only |
| `--cachePolicy=lru\|lu\|calu` | `RETENTION` | default `lru` matches `forwarding_suite()`'s default; `lu`/`calu` use `MaclarnLuPolicy` (Eq. 12/18) instead |

### Slot/period mapping

`pacer/engine.py` is a discrete-event simulator: one tick = one **slot**, and `T_D` (both the
content freshness lifetime and the duty-cycle period) is a **slot count**. ndnSIM is
continuous-time, so a slot needs a real duration: `--slotMs` (default 10ms, the round-trip-time
scale used elsewhere in this port), and `T_D` in real time is `--tdSlots * --slotMs`.
`MaclarnStrategy` tracks this as two separate clocks (`m_slotInterval`, `m_dutyPeriod`) —
`m_slotInterval` paces the probe-token bucket (Eq. 7: `PROBE_BUDGET` refills once per slot);
`m_dutyPeriod` is when belief resets and a confirmed fetch's free-ride ends (Eq. 2, Assumption
2). Passing only `slot-duration~` (no `period~`) to the strategy collapses `T_D` to 1 slot —
that was this file's state before this port's own units bug was found and fixed (see
[VALIDATION.md](VALIDATION.md)); always pass both when matching a specific `SimConfig`.

### Oracle info

`pacer/engine.py`'s ORACLE/FRESH policies (`run_simulation(..., info="oracle")`) are handed the
world's true `D_TRUE[c]`/`N_LINK[c]`/`RHO[c]` directly — only the within-period belief is
uncertain. Both example scenarios reproduce this via `MaclarnStrategy::SetOracleInfo()` /
`MaclarnLuPolicy::SetOracleRho()`, called once per producer with the exact values the scenario
itself drew. Without a registration for a name, the strategy falls back to flat globals
(`m_initialBelief=0.7`, `m_linkEstimate=0.8`) — useful only as a "what if the router doesn't
know the world" comparison, not as a stand-in for oracle info.

## Known limitations

- **Only the oracle-info forwarding path is ported.** No learned d̂/n̂/ρ̂ estimators, no
  exploration variants (`EXPLORE`), no online dual control (`DUAL_ONLINE`), no LA baseline. Cache
  retention only implements `"lru"`/`"lu"`/`"calu"` — not `"lfu"` or `"cfpc"`. This is enough to
  reproduce the oracle-PACER-vs-FRESH comparisons (the paper's central claim), not the learning
  or retention-rule-comparison figures — see [VALIDATION.md](VALIDATION.md) for exactly which
  figures that covers.
- **A pre-existing NFD bug, not introduced or fixed by this port**: under heavy PIT churn
  (rapid create/reject/destroy for the same name, which a high abandonment rate causes),
  `Assertion failed: (nte != nullptr), function erase, file pit.cpp` can crash the simulation.
  Traced to a FIB lookup returning zero next hops for a route that had just worked, consistent
  with a NameTree node being erroneously erased under same-tick churn. Root cause not fixed
  (would mean patching NFD's NameTree); mitigated by keeping λ calibrated away from the regime
  that triggers heavy abandonment. `docs/VALIDATION.md` and `results/README.md` both record
  which runs hit it.
- **NFD's `CsTracer` is a stub in this ndnSIM release** (`Connect()` never wires up the real
  hit/miss signal — see `utils/tracers/ndn-cs-tracer.cpp`) and `HopCount` doesn't drop to 1 on a
  cache hit either, so neither is a usable "served from cache" signal. Hit rate is instead
  derived as `delivered − probe_successes` (a cache hit never reaches the strategy at all, so it
  never fires `afterProbeSent`/`afterProbeOutcome` — see `MaclarnStrategy`'s probe-count
  instrumentation in `ndn-maclarn-simulation.cpp`).
- **`results/csv/*` and `results/plots/*` from `run_experiments.py` predate the oracle-info fix**
  (dated Jul 24, vs. the fix on Aug 25) and do not reflect the current, oracle-faithful
  strategy — see `results/README.md`'s note and [VALIDATION.md](VALIDATION.md) for the
  corrected numbers. Kept for the historical record, not as current results.
- **An unresolved SAT/probe-count gap between ndnSIM and the Python reference**, found and
  narrowed (but not closed) across six real bug fixes — see [VALIDATION.md](VALIDATION.md)'s
  "Open issue" section. ndnSIM over-delivers relative to Python with multi-producer caching, but
  *under*-delivers (and issues far fewer probe attempts than demand volume implies) in an
  isolated single-producer, no-cache case. The leading remaining hypothesis is something in
  NFD's own PIT-entry/retransmission lifecycle, not `MaclarnStrategy`'s decision logic, but this
  is not confirmed. Qualitative claims (oracle-PACER beats FRESH; demand-weighting concentrates
  probes on popular content) hold throughout; exact magnitudes do not yet match the paper's
  Python-generated figures.
- **`examples/ndn-maclarn-contention.cpp` was not touched by this session's fixes** and likely
  shares at least the `StrategyChoiceHelper::InstallAll()`-installs-on-every-node bug (bug #6
  above) — it wires up `MaclarnStrategy` the same way. Not verified or fixed here; flagged for
  whoever next works on that scenario.

## Provenance

Base simulator: [ndnSIM](http://ndnsim.net) (NS-3-based NDN simulator), [NFD](http://named-data.net/doc/NFD/)
and [ndn-cxx](http://named-data.net/doc/ndn-cxx/) — see the top-level `README.md`,
`AUTHORS.rst`, and `COPYING.md` for upstream attribution and licensing. The MACLaRN/PACER
additions documented here are this fork's own contribution, layered on top.
