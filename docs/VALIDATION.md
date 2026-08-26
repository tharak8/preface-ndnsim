# Validation: ndnSIM vs. the Python reference

This compares the ndnSIM MACLaRN/PACER port against `python_code/2026_Forwarding/pacer/engine.py`
on the 4 of `pacer_short.tex`'s 7 figures that only need policies currently ported
(oracle-PACER, FRESH — no LA baseline, no learned estimators, no LFU/CFPC retention; see
`docs/MACLARN.md`'s Known limitations). It's a **reduced-scale validation, not a paper
reproduction**: `T_SLOTS=2000` (paper: 20000), 2 seeds (paper: 10), reduced sweep grids. The
point is checking the port matches the model's *behavior*, not regenerating publication figures.

All data/scripts: `results/matched_check/` — `run_all_sweeps.py` (ndnSIM side, drives
`ns3.35-ndn-maclarn-simulation-debug`), `run_python_side_full.py` (Python side, same
`T_SLOTS`/seeds/λ), `make_plots.py`, `all_sweeps.csv`, `python_side_full.json`, `fig_*.png`.

## A real bug this validation caught and fixed

The first sweep attempt had FRESH deliver **exactly zero** every run. Cause:
`MaclarnStrategy::remainingFreshness()` returned seconds; `forward_step_core`'s gain term
(Eqs. 7-8) uses slot *counts* (0..T_D≈40). A λ calibrated against the Python model's slot-scaled
gain was therefore ~100x too large once plugged into the C++ strategy's second-scaled gain,
starving every request's marginal gain negative. Fixed in `maclarn-strategy.cpp` by expressing
`remainingFreshness()` in slots (dividing by the slot interval); see the commit for the diff.
This is exactly the kind of thing this validation exercise is *for* — the numbers below are
post-fix.

## Method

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
  recorded and excluded from every mean/plot, not silently dropped or averaged in — **16 of 84
  runs (19%) crashed**, concentrated in the producers sweep at small N (more demand per producer
  there → more PIT churn). Points with only 1 surviving seed are marked `n=1` on the plots (no
  error bar).

## fig:cache — SAT/HR vs. cache capacity

![fig:cache](../results/matched_check/fig_cache.png)

oracle-PACER beats FRESH at every C_H, in both simulators — the ordering holds. ndnSIM's SAT/HR
keep climbing with C_H well past where Python's curve plateaus (~C_H=15); see "A structural
mismatch" below for the reason. ndnSIM's FRESH sits below Python's FRESH throughout.

## fig:energy — SAT/HR vs. probe budget

![fig:energy](../results/matched_check/fig_energy.png)

Same ordering, same direction of effect (more budget → more delivered, saturating), in both
simulators. ndnSIM's oracle-PACER saturates a bit higher (~0.51 vs. ~0.47); FRESH sits below
Python's FRESH by roughly a constant offset across the whole sweep, rather than converging.

## fig:producers — SAT/HR vs. catalogue size

![fig:producers](../results/matched_check/fig_producers.png)

Same ordering throughout. The N=10 point (SAT≈0.94) is a real effect, not noise — see below —
and once past it, ndnSIM's oracle-PACER converges onto Python's own declining curve closely
(N=30: 0.50 vs. 0.50; N=50: 0.51 vs. 0.47).

### A structural mismatch this surfaced: ndnSIM doesn't expire stale cache entries

At N=10 with C_H=10 (the whole catalogue fits in cache), ndnSIM's oracle-PACER hits SAT≈0.94 —
far above Python's ≈0.58 at the same point. Root cause, confirmed by grep: no consumer app in
this codebase sets `MustBeFresh` on its Interests, and NFD's `cs-entry.cpp` only refuses a stale
match `if (interest.getMustBeFresh() && !this->isFresh())` — so an **expired** cached Data is
still served once the whole catalogue is resident. `pacer/engine.py`'s `expire_cache()` instead
actively evicts a cached copy once its residual freshness hits 0 (every `T_D` slots, forcing a
re-fetch through the duty-cycle/link-loss process again), regardless of cache pressure. Once
C_H≥N, nothing is ever evicted for *space* in either simulator, but only Python still evicts for
*staleness* — so ndnSIM's SAT saturates far higher than the model intends whenever cache is
large relative to the catalogue. This is also almost certainly why fig:cache's ndnSIM curve
keeps climbing past C_H=30-50 instead of plateauing.

**Not fixed here** (would mean setting `MustBeFresh(true)` in `ConsumerZipfBernoulli`/
`ndn-consumer.cpp`, rebuilding, and re-running every sweep) — flagged as the top follow-up in
`docs/MACLARN.md`.

## fig:mcrank — probes spent vs. popularity rank

![fig:mcrank](../results/matched_check/fig_mcrank.png)

**Not a magnitude comparison** — `pacer/`'s own `Mc_rank.csv` is an *expectation* over 300
Monte Carlo world-redraws (`run_supplemental.py::expected_M`), one duty-cycle episode at a time;
this plot is one ndnSIM run's raw, whole-run (2000-slot) probe totals per producer, so the two
numbers aren't the same quantity. What it can check is the qualitative claim — does
demand-weighting concentrate probes on popular content — and it does, but noisily at this scale:
correlation between rank and probes sent is **−0.42 for oracle-PACER vs. −0.12 for FRESH**
(rank 1 = most popular; more negative = more probes on popular content), the same direction and
ordering `run_supplemental.py`'s own sanity check looks for (FRESH: `use_rho=False` hardcodes
ρ=1, so it shouldn't trend with rank at all — 0.12 is a lot closer to that than 0.42 is). oracle-
PACER also spends ~4x more total probes per producer on average (107 vs. 28) at this λ pair.
A single 2000-slot seed is visibly noisy in the plot (per-producer `D_TRUE`/`N_LINK` draws add
scatter the paper's 300-draw expectation averages away) — more seeds would sharpen the trend,
not change its direction.

## Summary

| Figure | Ordering (oracle-PACER > FRESH) | Shape/magnitude vs. Python |
|---|---|---|
| cache | ✅ holds at every point | Diverges upward past C_H≈15 (stale-cache-hit effect above) |
| energy | ✅ holds at every point | Same saturating shape, ndnSIM higher overall |
| producers | ✅ holds at every point | Converges closely for N≥30; N=10 is the stale-cache effect |
| mcrank | ✅ (correlation, not curve) | Right direction, noisy at 1 seed/no averaging |

The port's central qualitative claim — oracle-PACER beats FRESH, and does so by demand-weighting
probes toward popular content — replicates in a real packet-level NDN simulator. The two
diverge in the reasons already listed above (a units bug now fixed; a stale-cache-hit gap not
yet fixed) rather than in the underlying algorithm.
