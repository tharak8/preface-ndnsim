# Validation: ndnSIM vs. the Python reference

This compares the ndnSIM MACLaRN/PACER port against `python_code/2026_Forwarding/pacer/engine.py`
on the 4 of `pacer_short.tex`'s 7 figures that only need policies currently ported
(oracle-PACER, FRESH — no LA baseline, no learned estimators, no LFU/CFPC retention; see
`docs/MACLARN.md`'s Known limitations). This document is also the record of six real bugs the
validation process itself found and fixed, and one it found and did **not** resolve.

Two scales appear below:
- **Reduced-scale** (`results/matched_check/`): `T_SLOTS=2000` (paper: 20000), 2 seeds (paper:
  10), reduced sweep grids — a fast (~15-90 min) smoke test used while iterating on fixes.
- **Full-scale** (`results/matched_check_full/`): `T_SLOTS=20000`, 10 seeds, the paper's exact
  sweep grids — the actual comparison point for the paper.

## Six bugs found and fixed during this validation

Each was found by a plot or number not matching Python's reference, then confirmed by a targeted
code-level check (not just re-running and hoping) before being called a bug. In order found:

1. **Gain formula used seconds where the model uses slot counts.** `MaclarnStrategy::
   remainingFreshness()` returned real seconds; `forward_step_core`'s gain term (Eqs. 7-8) is
   computed in slot *counts* (0..T_D≈40). A λ calibrated against Python's slot-scaled gain was
   therefore ~100x too large once plugged into the C++ strategy's second-scaled gain, silently
   starving every request's marginal gain negative — the first sweep attempt had FRESH deliver
   **exactly zero**, every run. Fixed by expressing `remainingFreshness()` in slots.
2. **Stale cache entries were still served.** No consumer app set `MustBeFresh` on its Interests,
   and NFD's `cs-entry.cpp` only refuses a stale match `if (interest.getMustBeFresh() &&
   !this->isFresh())` — so an *expired* cached Data kept being served once the whole catalogue
   was resident. `pacer/engine.py`'s `expire_cache()` actively evicts a stale copy every `T_D`
   slots regardless of cache pressure; ndnSIM wasn't. This was the dramatic one: `fig:producers`'
   N=10 point (whole 10-item catalogue fits in a C_H=10 cache) went from SAT≈0.94 to SAT≈0.62
   (Python: ≈0.58) once fixed — see `ConsumerZipfBernoulli::SendPacket()`'s `setMustBeFresh(true)`.
3. **`MaclarnLuPolicy` was hardcoded, but `forwarding_suite()`'s default is plain LRU.**
   `pacer/config.py`'s `RETENTION` default is `"lru"` (its own comment: "every number in
   results_learning_v2/ was produced under LRU, NOT under the paper's U_c rule"), but
   `ndn-maclarn-simulation.cpp` always installed `nfd::cs::maclarn-lu` (the smarter,
   popularity×freshness Eq. 11/18 policy), regardless of flags — comparing "smart forwarding +
   smart caching" (ndnSIM) against "smart forwarding + plain-recency caching" (Python). Added a
   `--cachePolicy=lru|lu|calu` flag, defaulted to `lru` (NFD's stock `nfd::cs::lru`) to match.
   Empirically this barely moved the number that motivated it (see "Open issue" below) but is
   still the methodologically correct default.
4. **A "confirmed" producer got free, unthrottled forwarding.** Once any probe succeeded within a
   duty-cycle period, `MaclarnStrategy` gave every further request for that name infinite gain
   *and* skipped the probe-budget token bucket entirely for the rest of the period — silently
   violating the single-radio energy budget (Eq. 7). `forward_step_core` has no such bypass:
   belief pinned at 1.0 (Assumption 3) just makes for a strong (not infinite) gain that still
   competes for `PROBE_BUDGET` like everything else. Fixed by removing the bypass; a confirmed
   producer's requests now go through the same gain/budget check as any other.
5. **Belief-period phase drifted on every rollover.** `refreshPeriod()` set
   `state.periodStart = now` on a period rollover instead of advancing by whole multiples of
   `m_dutyPeriod` — so an idle name's belief re-drew a fresh, optimistic D_TRUE prior on *any*
   touch after a gap, regardless of how many real periods actually elapsed while it sat idle.
   Fixed to advance by exact period multiples, keeping the name's phase locked to its original
   first-touch boundary.
6. **`StrategyChoiceHelper::InstallAll()` installs on every node, not just the router.**
   `InstallAll(prefix, strategy)` is `Install(NodeContainer::GetGlobal(), prefix, strategy)` — it
   was putting a *separate* `MaclarnStrategy` instance (its own token bucket, its own per-name
   belief map) on every producer and consumer too, not just the router. A consumer's own outgoing
   Interest is a locally-incoming Interest to its own node's forwarding pipeline
   (`m_appLink->onReceiveInterest`), so every consumer was independently gain-checking and
   budget-throttling its own traffic before it ever reached the router — confirmed via
   `NS_LOG=ndn-cxx.nfd.MaclarnStrategy`: the constructor log line fired once per node (201 extra
   times in a 202-node topology), and belief was visibly resetting to the fresh D_TRUE prior
   between consecutive requests for the same name, meaning each node's own instance never
   accumulated state the way the router's should. Fixed to
   `StrategyChoiceHelper::Install(router, prefix, strategy)` (router only).

Fixes 1 and 2 produced large, confirmed, directionally-expected corrections. Fixes 3-6 are all
real, defensible correctness improvements (kept regardless) but none of them closed the specific
residual gap described next — 4 and 6 in particular were motivated by a specific hypothesis about
that gap, tested directly, and the hypothesis didn't hold up.

## Open issue: an unresolved SAT/probe-count gap

Even after all six fixes, two related discrepancies remain, pointing in *different* directions
depending on scenario, which is itself informative (rules out a single simple explanation):

- **Multi-producer, with caching** (`N=50`, sweeping `C_H`): ndnSIM's oracle-PACER SAT keeps
  climbing well past where Python's plateaus — e.g. at `C_H=30`, ndnSIM lands around 0.6-0.73
  across different fix attempts vs. Python's 0.4661. ndnSIM *over*-delivers.
- **Single producer, no caching** (`N=1`, `C_H=0`, fixed `D_TRUE=0.6`/`N_LINK=0.7` both sides):
  ndnSIM's SAT is 0.33 vs. Python's 0.56-0.60, and — more tellingly — ndnSIM issues only ~2,074
  total probe attempts over 20,000 slots (≈2% of the available 100,000 probe-token-slots) with a
  per-probe success rate of ~15%, while Python issues ~12,320 probes at a 64% per-probe success
  rate over the same horizon. ndnSIM *under*-delivers, and specifically under-*probes* relative
  to demand volume, in a way none of the six fixes above (including the multi-instance one,
  which was the leading hypothesis for this) changed at all — probe count was bit-for-bit
  identical (2074) before and after fix 6.

Both numbers are real, reproducible, and not explained by any bug found so far. The isolated
case's low probe count in particular suggests something in **NFD's own PIT-entry/retransmission
lifecycle** — whether a timed-out probe's PIT/out-record state clears in time for the next
arrival to trigger a genuinely new attempt at the rate demand requires — rather than anything in
`MaclarnStrategy`'s own decision logic, but this was not confirmed; it would need a
line-by-line trace of NFD's PIT internals against Python's per-slot loop to actually resolve, not
another round of guess-and-rebuild. **Flagged here as open, not silently absorbed into the
numbers reported.**

## Method (reduced-scale)

- Base scenario: N=50 producers, C=200 consumers, γ=0.05, s=0.8, T_D=40 slots (slot=10ms),
  C_H=10, probe budget=5, matching `pacer/config.py`'s `forwarding_suite()`.
- λ: fixed per arm at the paper's own calibrated values (`experiments/run_r18_fill_grid.py`):
  1.5930 (oracle-PACER), 12.2131 (FRESH) — not recalibrated per sweep point.
- oracle-PACER = `MaclarnStrategy` with `SetOracleInfo()`/`SetOracleRho()` wired to the true
  per-producer `D_TRUE`/`N_LINK`/`RHO` (demand-weighted); FRESH = same strategy,
  `--demandWeighted=false` (Eq. 10's ρ_c forced to 1).
- HR is derived as `(delivered − probe_successes) / issued` (NFD's `CsTracer` is a stub in this
  ndnSIM release — see `results/README.md` — so hit/miss isn't observable directly; a cache hit
  never reaches the strategy, so it never fires `afterProbeSent`/`afterProbeOutcome`).
- Runs that hit the pre-existing NFD NameTree/PIT assertion crash (`docs/MACLARN.md`) are
  recorded and excluded from every mean/plot, not silently dropped or averaged in.

The reduced-scale plots below (`fig_cache.png` etc.) predate fixes 3-6 and the MustBeFresh number
in `fig:producers` reflects fix 2 only — see the full-scale results (once complete) for numbers
under all six fixes.

## fig:cache — SAT/HR vs. cache capacity

![fig:cache](../results/matched_check/fig_cache.png)

oracle-PACER beats FRESH at every C_H, in both simulators — the ordering holds throughout every
fix iteration. Magnitude diverges per the open issue above.

## fig:energy — SAT/HR vs. probe budget

![fig:energy](../results/matched_check/fig_energy.png)

Same ordering, same direction of effect (more budget → more delivered, saturating), in both
simulators; magnitude diverges per the open issue above.

## fig:producers — SAT/HR vs. catalogue size

![fig:producers](../results/matched_check/fig_producers.png)

Same ordering throughout. The N=10 point (SAT≈0.62 post-MustBeFresh-fix, was ≈0.94) is the
clearest confirmed win of this validation pass — see bug #2 above.

## fig:mcrank — probes spent vs. popularity rank

![fig:mcrank](../results/matched_check/fig_mcrank.png)

**Not a magnitude comparison** — `pacer/`'s own `Mc_rank.csv` is an *expectation* over 300 Monte
Carlo world-redraws (`run_supplemental.py::expected_M`), one duty-cycle episode at a time; this
plot is one ndnSIM run's raw, whole-run probe totals per producer. What it can check is the
qualitative claim — does demand-weighting concentrate probes on popular content — and it does:
correlation between rank and probes sent is **−0.42 for oracle-PACER vs. −0.12 for FRESH** (rank
1 = most popular; more negative = more probes on popular content), matching the direction
`run_supplemental.py`'s own FRESH-shouldn't-trend-with-rank sanity check looks for.

## Summary

| Figure | Ordering (oracle-PACER > FRESH) | Magnitude vs. Python |
|---|---|---|
| cache | ✅ holds at every point, every fix iteration | Open issue (see above) |
| energy | ✅ holds at every point | Open issue (see above) |
| producers | ✅ holds at every point | N=10 anomaly resolved (bug #2); rest: open issue |
| mcrank | ✅ (correlation, not curve) | Not attempted (different quantity, see above) |

The port's central qualitative claim — oracle-PACER beats FRESH, and does so by demand-weighting
probes toward popular content — replicates in a real packet-level NDN simulator, across every one
of the six fixes above. Exact magnitude agreement does not yet hold, and the reason is not fully
understood — reported here as an open problem rather than tuned away or silently smoothed over.
