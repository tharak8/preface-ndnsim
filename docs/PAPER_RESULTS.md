# The experiment campaign

Every figure and table in the manuscript is produced by the campaign in `results/paper/`. This
document is the protocol: what is run, how it is calibrated, what is checked before anything is
published, and what the campaign found.

## How a number reaches a figure

```
scenario SUMMARY line  ->  results/paper/*.csv  ->  data/*.csv  ->  results/preface-data.tex  ->  figure
                             run_grid.py           make_paper_csvs.py   tools/inline_data.py
```

Every plotted series is inlined into `results/preface-data.tex`; nothing reads an external results
directory at build time. Prose numbers travel a parallel path: `make_numbers.py` and its siblings
emit LaTeX macros into `results/preface-*.tex`, and the manuscript cites the macro rather than a
literal. **A number that is not behind a macro will not update when the data does** — that is the
failure mode this pipeline exists to prevent.

## Run protocol

**One transmission per minislot (since 2026-10-23).** The system model gives the edge router a
single radio that makes exactly one transmission per minislot: one probe or fetch, to any one
producer. Every run enforces it twice: the strategy plans within `--probeBudget=1`, and a radio
gate on the router's forwarder (`--radioCap=1`, `Forwarder::setUpstreamSlotCap`) holds every
strategy -- including stock BestRoute, Multicast and ASF, which have no notion of a slot -- to at
most one Interest toward the producers per slot, queueing the rest FIFO for the next free slot.
The SUMMARY line reports what the gate held back (`radio_deferred`) and discarded unsent
(`radio_discarded`). Energy targets are in probes per minislot: nominal 0.4 (the earlier 2.0 of a
five-probe slot), budget levels 0.1 / 0.4 / 0.98, and the energy axis is the target E* in
0.1..1.0 with lambda bisected per point. The earlier B = 5 campaign (B = 50 for the caching suite)
is archived unmodified in `results/paper/archive-b5/`; `run_b1.sh` re-runs everything.

Two details are protocol, not preference:

- **One population, ten traffic seeds — except where a shape is being measured.** A sweep draws
  the producer population once (`--worldSeed` held fixed) and varies only `--trafficSeed`, so its
  error bars are over traffic realisations. Varying ns-3's `RngRun` alone redraws the population
  too, giving wider bars that are not comparable. Where a claim is about a *level* or a per-rank
  *shape* rather than a within-population comparison, the experiment runs over many populations
  instead — see [`docs/CORRECTNESS.md`](CORRECTNESS.md), "One producer population is not enough".
- **Where `lambda` comes from is per figure.** The energy and catalogue sweeps hold it at the
  baseline calibration. The capacity sweep recalibrates per (capacity, arm) to a common realised
  energy; the mechanism figure recalibrates per (budget level, arm) to 0.5 / 2.0 / 4.9
  probes/slot; the retention suite recalibrates per rule per point. Bisection runs at a shorter
  horizon than the sweep, and `verify.py` checks that shortcut rather than assuming it.

Comparing energy-aware policies at a common `lambda` is the standard error in this literature.
Every comparison here is made at **matched realised energy** instead: each policy's price is
bisected to the same measured energy at every swept point.

## Workflow

```
cd ns-3 && ./waf configure --enable-examples -d optimized && ./waf build
cd results/paper
python3 calibrate.py cache mcrank                                 # -> lambda.json
python3 run_grid.py energy producers cache mcrank --workers 28    # -> runs.csv (resumable)
python3 verify.py                                                 # protocol checks
python3 make_paper_csvs.py --dry-run                              # then without --dry-run
cd ../../python_code/2026_Forwarding && python3 tools/inline_data.py && latexmk -pdf PreFACE
```

Each `*_runs.csv` is one row per run, long format, and is the resume state: re-running a runner
skips any `(figure, X, arm, seed)` that already succeeded.

**The two-checkout gotcha applies to every rebuild.** `ns-3/src/ndnSIM/` is a separate checkout;
`./waf` compiles that copy, not the top-level sources. Copy edited files across before building
(see [`docs/PreFACE.md`](PreFACE.md)).

Reproducing from scratch: `test_runners.py`, then `run_all.sh`, then the generators below, then
`tools/inline_data.py` and `latexmk -pdf PreFACE`.

## Campaign totals

| Campaign | runs | failures |
|---|---|---|
| `runs.csv` (energy, catalogue, capacity x2, skew, load, mechanism x2) | 1894 | 8 |
| `curves_runs.csv` (energy frontier vs. stock NFD) | 220 | 0 |
| `caching_runs.csv` (retention suite) | 3100 | 0 |
| `worlds_runs.csv` (population sampling) | 1320 | 0 |
| contention (shared lr-wpan medium) | 85 | 0 |
| wake-schedule robustness | 60 | 0 |
| **total** | **6679** | **8** |

All 8 failures are the documented PIT assertion ([`docs/CORRECTNESS.md`](CORRECTNESS.md)); every
one is recorded and excluded rather than silently averaged over. `verify.py` passes on the final
state.

Generated artefacts, all rebuilt by rerunning their generator:

| File | Generator | Contents |
|---|---|---|
| `data/*.csv` | `make_paper_csvs.py`, `make_curves_caching.py` | the plotted series |
| `results/preface-numbers.tex` | `make_numbers.py` | prose macros |
| `results/preface-worlds.tex` | `make_worlds_table.py` | the population table |
| `results/preface-nfd.tex` | `make_nfd_table.py` | the NFD comparison table |
| `results/preface-wake.tex` | `make_wake_numbers.py` | wake-schedule robustness |
| `results/preface-referee.tex` | `make_referee_numbers.py` | contention and delay-tail figures |
| `data/PROVENANCE.json` | `make_paper_csvs.py` | per-file column provenance |

`data/PROVENANCE.json` records, per file, which columns are simulator output. The analytical
curves (`Y_*_analytical*`) are closed-form and never simulator output; the `Y_learned*` columns
are not produced by this simulator either, and the manuscript labels them.

## What the campaign found

### The energy frontier against stock NFD

At matched realised energy (~3.21 probes/slot: this strategy at `lambda=1.0`, BestRoute at its
shipped 10 ms suppression interval):

| at E = 3.21 probes/slot | PreFACE | BestRoute | |
|---|---|---|---|
| `J` per issued request | 18.80 | 15.85 | PreFACE +18.6% |
| `HR` | 0.354 | 0.333 | PreFACE +6.6% |
| `SAT` | 0.568 | **0.972** | BestRoute far ahead |
| mean delay (slots) | 0.46 | **83.1** | BestRoute two orders higher |
| p99 delay (slots) | 5.59 | **669** | 120x |

The budgeted policy leads on the objective it maximises and on hit rate, and loses decisively on
satisfaction. The mechanism is in the delay column: an NFD strategy re-expresses an aggregated
Interest until its lifetime runs out, converting delay into eventual service, while a budgeted
policy resolves an item within its period or abandons it. BestRoute's median delay is 2.1x the
content lifetime, so more than half its "served" requests carry zero residual freshness.

**BestRoute, Multicast and ASF are indistinguishable here** (SAT 0.9720/0.9716/0.9724, energy
3.214/3.214/3.218). Each content has one producer, so there is one nexthop per name and the three
differ only in choosing among nexthops. They are reported as one operating point, with the
coincidence stated rather than hidden.

Two things this measurement corrected. First, `MulticastStrategy` *does* apply retransmission
suppression — the same 10 ms/x2/250 ms constants as BestRoute, differing only in deciding per
upstream rather than per PIT entry, which is the same decision when there is one upstream.
Second, the baselines' delay initially read exactly 0.00 slots; that was not a fast baseline but
an untouched variable, since the delay accumulator was only incremented inside this strategy's
own episode signal. The generic path now carries its own accumulator. A zero in a results table
is indistinguishable from a real measurement of zero, which is why it is recorded here.

### The retention suite

3100 runs, five rules at matched realised energy with `lambda` recalibrated per rule per point.
The two axes carry **different reuse horizons and must be read separately**: the capacity axis
runs at `R_D = T_D` (a copy expires with its content), the channel axis at `R_D = 10 T_D`.

Pricing retention by residual utility is what separates the rules, and the horizon sets how much
it is worth. On the capacity axis the link-aware rule leads LRU by 0.0-7.3% on satisfaction, LFU
by 6.7-10.7% and CFPC by 3.2-8.5%. On the channel axis, where a copy stays servable for ten
content lifetimes, the same three leads reach 44.8%, 54.4% and 13.5% wherever the channel
delivers at all.

The two margins move in *opposite directions* on the capacity axis. The lead over LRU closes as
capacity grows and the store holds the hot set under either rule. The lead over CFPC widens,
because CFPC evicts by recency once an item is admitted, so the slots it gains as the store grows
are not ranked by what holding them is worth.

LFU is the weaker of the two conventional rules, for a structural reason: a hit count cannot
promote an item until it has already been served from cache, so a freshly fetched copy of a
popular item enters at the bottom of the ranking.

**A known deviation, with its signature measured.** The Content Store has no active expiry (see
[`docs/PreFACE.md`](PreFACE.md)), so a stale copy occupies a slot it would not occupy in the
model. That is not uniform across rules:

| hit rate | LRU | LFU | CFPC | LU | CALU |
|---|---|---|---|---|---|
| `R_D = 20` (copies expire fast) | 0.0595 | **0.0259** | **0.0284** | 0.0637 | 0.0637 |
| `R_D = 200` (copies stay servable) | 0.0903 | 0.0835 | **0.1828** | 0.1936 | 0.2071 |

LFU and CFPC are hit hardest when copies expire quickly, and CFPC recovers to near-LU when they
do not — exactly what a missing expiry predicts, since LRU demotes an unused stale copy on its
own whereas a frequency- or popularity-ranked rule keeps a copy that accrued hits before it went
stale. It is documented rather than fixed because the fix is not local: giving the store active
expiry changes which fresh entries are evicted in *every* configuration. The direction of the
bias is known, it favours the baselines' critics rather than this tree's own rule, and the
central ordering holds under both horizons.

**One degenerate point.** The channel sweep at a link ceiling of 0.05 has a target energy of
zero: with uniform popularity and links capped at 0.05 the largest achievable gain equals the
fixed price exactly, so the threshold admits nothing and every rule is calibrated to spend
nothing. That is a real property of the operating point, not a failed run, and
`make_curves_caching.py` prints it as a warning so it cannot be read as a retention result.

### The mechanism figure needed a per-population protocol

Which contents clear the threshold at a tight budget is fixed by the population draw, so a
single-population curve is a step function of that one draw and no amount of traffic averaging
smooths it. This figure alone therefore runs over 30 producer populations while every sweep stays
on one. Averaged that way, the demand-weighted arm spends 5.92x what the freshness-only arm
spends on the head at a tight budget, abandons 16 of 50 ranks outright, and the concentration
softens to 1.75x and 1.17x as the budget relaxes — with nothing abandoned at the slack budget.

One structural feature is worth noting: at the slack budget both curves peak around rank 4-6
rather than rank 1. The most popular content is also the most cached, so its requests are served
from the store and never open an episode to probe for.

**The balanced panel.** The PIT assertion reproduced deterministically in 4 of 90 runs of this
figure, at the slack budget only. Those four populations are *not* a random subset: where they do
complete they run 0.026-0.041 higher on satisfaction than the other 26, in both arms. Dropping
them from the one affected curve would have moved that curve relative to the others for a reason
unrelated to policy. `make_paper_csvs.py` instead averages every curve of this figure over the
same 26 populations, so the residual bias applies to all curves equally and the comparison is
untouched. The dropped populations are recorded in `data/PROVENANCE.json`.

### The learning-automata baseline

The LA baseline reproduces its defining structural property: satisfaction is **flat across the
whole energy-budget axis**, because LA as published has no representation of an energy budget.
The budgeted policy beats it at every point of both sweeps.

Its mean delay is the sharp diagnostic and is worth keeping as a regression check: LA resolves an
episode in the slot it opens — probe, then either fetch or give up — so its delay is **0 by
construction**. A first implementation returned 11.09 slots and satisfaction 0.599, because
episodes whose content had already spent its attempt for the period were left pending rather than
deleted and went on to be fetched later. Strikes are counted per *content*, not per episode, and
such an episode must be deleted immediately.

### Contention and wake-schedule robustness

Two campaigns test assumptions the point-to-point scenario makes.

**A shared medium.** `examples/ndn-preface-contention.cpp` puts the router and producers on one
IEEE 802.15.4 channel with real CSMA-CA. Demand weighting survives — the demand-weighted arm
beats the best freshness-only configuration at or below its own energy in 7 comparisons of 7 —
but the per-slot probe lifetime the formulation assumes does not: the contended round-trip time
is **95 slots** (p95 398) against the one slot a probe is given, so only 1.4-6.3% of probes are
answered. The conclusion drawn in the manuscript is to claim the results for scheduled access
rather than for contended media.

**A misspecified wake schedule.** The belief update is an exact posterior only for a Bernoulli
wake schedule. Running both arms against deterministic and phase-jittered schedules at matched
energy (1.98-2.04 probes/slot), the advantage survives all three: +16.7% (18.8 sigma) on
Bernoulli, +34.3% (46.1 sigma) on deterministic, +12.2% (6.4 sigma) on jittered. Degradation is
graceful, so a deployment on a scheduled low-power MAC is inside the range the design covers even
though the belief update is no longer its exact posterior there.
