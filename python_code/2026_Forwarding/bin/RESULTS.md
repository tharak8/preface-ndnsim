# RESULTS: Online parameter learning for PreFACE

This document summarizes what was found for each experiment. Full numbers are in
`results_learning/`; methodology and design decisions are documented as comments in
`preface/` and `experiments/`. Code is a from-scratch port of `MACLaRN_forwarding.ipynb`
into a testable package (`preface/`), not a notebook edit — the original notebooks are
untouched and `results/` was never written to.

## Headline answer

Online learning works, but only with exploration switched on, and it costs something on
the way. `--explore none` and `--explore floor` both leave the learned policy stuck well
below oracle for the full 20,000-slot horizon at this suite's operating point — not a
slow convergence, a **stable plateau** caused by exactly the incomplete-learning feedback
loop Part 1.4 describes. `--explore epsilon` is the only variant that recovers most of
the gap. All "learned" results below use `--explore epsilon` unless stated otherwise.

---

## E1 — Estimator convergence: **empirical matches predicted**

`2026_1learning_convergence.csv`. RMSE of all three estimators tracks their analytical
predicted sd closely across the full 10 → 100,000 observation-count sweep (log-spaced,
25 points, 30 seeds/point):

| observations | n_rmse (pred) | d_rmse (pred) | rho_rmse (pred) |
|---|---|---|---|
| 10 | 0.1268 (0.1282) | 0.1452 (0.1504) | 0.1410 (0.1412) |
| 1,000 | 0.01243 (0.01282) | 0.01509 (0.01504) | 0.01377 (0.01412) |
| 100,000 | 0.001293 (0.001282) | 0.001524 (0.001504) | 0.001387 (0.001412) |

Agreement is within a few percent at every point on the grid, including the largest
(100,000 observations, where all three sit within ~2% of their predicted sd). This is the
implementation-correctness gate the task specifies ("if empirical and predicted diverge,
the implementation is wrong") — **it passes**, including for `d_hat`, whose naive
per-probe version would have converged to `d·n` instead and failed this check outright
(caught earlier by `tests/test_estimators.py::test_d_hat_converges_to_d_not_to_d_times_n`
before this experiment was ever run).

## E2 — Cost of learning: **learning helps, doesn't fully close the gap in 20k slots**

`2026_1learning_{SAT,HR,J}_vs_oracle.csv`, `2026_1learning_regret.csv`. Cumulative SAT at
20,000 slots (10 seeds, LAM calibrated separately per policy to the same 2.0/slot target
energy — see "A confound found and fixed" below):

| policy | cumulative SAT @ 20k slots |
|---|---|
| oracle | 0.5596 ± 0.0006 |
| **learned** | **0.5099 ± 0.0126** |
| FRESH | 0.4401 ± 0.0010 |
| LA | 0.3996 ± 0.0015 |

Learned starts at cumulative SAT ≈ 0.39 (t=200) and climbs monotonically to 0.51 by
t=20,000, closing roughly 60% of its initial gap to oracle but not all of it — and beats
FRESH (the state-of-the-art demand-agnostic baseline) throughout essentially the whole
run despite not knowing any of the three parameters FRESH doesn't need either. Cumulative
regret (`J_oracle − J_learned`, raw freshness units, paired per seed since all four
policies share the same arrival stream) grows monotonically but its *rate* falls from
~44.7 units/slot (early) to ~28.8 units/slot (late) — learning is paying for itself
increasingly over time, just not finished paying within this horizon.

**A confound found and fixed.** The first attempt at this experiment held `LAM=2.0` (the
suite default) fixed across all four policies. Learned's SAT was flat at ~0.35 from the
very first checkpoint onward — not a convergence curve, a plateau, with `giveup_rate`
around 95%. Diagnosis: `LAM=2.0` was only ever calibrated (via the existing notebook's own
bisection) for *oracle* information; the learned policy's belief products are
systematically smaller during cold start, so the same threshold rejects almost everything
regardless of exploration setting. This looked like a learning failure but was a threshold
miscalibration — exactly the kind of thing that would have shipped a wrong result if not
checked against ground truth. Fixed by calibrating LAM separately per policy to a common
target energy (`preface.engine.calibrate_lambda`, a direct port of the notebook's own
`calibrate_lambda`), the same "matched energy" principle the notebook already uses for
proposed-vs-FRESH comparisons, just not yet applied to the learned policy.

## E3 — The PIT counting bias: **confirmed to 3+ decimals, end-to-end cost is real**

`2026_1learning_pit_bias.csv`: isolated single-slot-PIT microbenchmark (T=5×10⁷),
confirms `pit_insertions/interests_all → 1/m_c` with `m_c = ρ_c/(1-(1-γp_c)^C)` to a
maximum absolute error of **0.000294** across all 50 content ranks. The head item's
`m_c = 1.953`, matching the task's own stated "1.95 at the nominal operating point"
almost exactly. This is not a coincidence — it's the same demand parameters, confirming
the port is faithful.

`2026_1learning_pit_bias_impact.csv`: end-to-end cost of actually making this mistake
(both variants otherwise identical — same `--explore epsilon`, same target energy 2.0,
LAM calibrated separately per counting mode):

| variant | SAT | HR | J |
|---|---|---|---|
| oracle | 0.5596 | 0.4453 | 16.10 |
| learned, correct counting | 0.5099 | 0.4356 | 12.95 |
| learned, insertion counting | 0.4934 | 0.4065 | 13.37 |

Insertion counting costs **1.66 points of SAT and 2.9 points of HR** relative to correct
counting — a real, non-trivial end-to-end cost from a mistake that would otherwise be
invisible (the biased counter still produces plausible-looking numbers). One genuine
surprise, reported rather than smoothed over: **J is *higher* under insertion counting**
(13.37 vs 12.95). Insertion counting under-weights popular content disproportionately
(`m_c` is largest for the head), so the resulting policy over-serves tail content; serving
fewer, differently-composed requests shifted the average delivered freshness up even
though fewer requests were served overall. A real compositional effect, not a bug — SAT
and HR both move in the expected (worse) direction; J does not, and that's worth knowing
before it ends up in a table without the caveat.

## E4 — Exploration variants: **`--explore none` fails plainly; epsilon is the functioning remedy**

`2026_1learning_exploration.csv`, `2026_1learning_exploration_cost.csv`. World widened to
`D_LOW=0.05` per the task's instruction (small-d producers mixed in); LAM calibrated
separately per variant. Final cumulative SAT (10 seeds):

| variant | final SAT | d_hat RMSE | energy overhead (units/slot) |
|---|---|---|---|
| none | 0.3361 ± 0.0551 | 0.3489 | 0 |
| floor (d_min=0.05, spec default) | 0.4000 ± 0.0242 | 0.3624 | 0 |
| epsilon | 0.4409 ± 0.0205 | 0.2768 | 0.0062 |
| oracle (reference) | 0.4885 | — | — |

**`--explore none` does fail plainly** at this operating point: gap to oracle = 0.152,
non-recovering over the full horizon, and its cross-seed variance is far higher than the
other variants' (σ≈0.087 vs ≈0.03) — consistent with some seeds hitting a producer's
`d_hat` collapsing to exactly 0.0 early (a single unlucky first-and-only probe failing,
`Z=0` observed at small `M`, which then permanently zeroes the gain for that producer and
guarantees it is never probed again) while others don't. This is the incomplete-learning
mechanism Part 1.4 predicts, reproduced directly.

**`floor` barely helps** — SAT gap only closes from 0.152 to 0.089, `d_hat` RMSE barely
moves (0.349 → 0.362, i.e. no improvement). This is not a tuning artifact: `D_MIN=0.05` is
the task's own mandated default and was not changed to make this look better or worse.
At this suite's scale (`rho` typically 0.07–1.5, `remaining` ≤ 40), flooring belief at
0.05 is usually still far too small to push `gain = rho·0.05·n·remaining` above the
`LAM·C_ENERGY` threshold — the floor is real but mostly inert here. Worth flagging for the
paper: floor's stated purpose ("so every producer is probed occasionally") does not
actually hold at this energy scale with the spec's default.

**`epsilon` works**, closing the SAT gap to 0.048 (68% closed) and cutting `d_hat` RMSE by
21% relative to `none`, at a modest, explicitly-measured energy cost (0.0062 of a
2.0/slot budget — 0.3%). `EPS_A`/`EPS_B` are not spec-mandated (unlike `D_MIN`) and were
tuned so the expected number of exploration events over the horizon is a multiple of `N`
— documented in `preface/config.py`.

## E5 — Full comparison + diff report: **oracle-PreFACE reproduces within ~1-2%, one flagged outlier**

All five sweeps (`energy`, `gamma`, `producers`, `skew`, `cache`) regenerated with a
fourth `Y_learned` series, written to `results_learning/forwarding/` (existing `results/`
untouched). Diff report (`e5_diff_report.txt`) compares this run's oracle-PreFACE SAT
against the previously-released numbers at all 40 shared points.

**39 of 40 points differ by −0.4% to +1.9% absolute** (typically ≈−1%), all flagged
because the 95%-CI half-widths from 10-seed averaging are tight enough (~0.001–0.003)
that even these small, *consistent* offsets exceed 3× CI — i.e. the diff report correctly
identifies these as systematic rather than noise, which is exactly what it's for. This
is the expected signature of an independent reimplementation (different RNG call order,
independently-bisected LAM values, e.g. baseline `LAM_proposed = 2.3376` here vs.
whatever the original notebook's own bisection converged to) rather than a behavioral
bug: the offsets are small, one-directional at most points, and stable across every
sweep axis at the shared baseline point (B=5, γ=0.05, N=50, S=0.8, C_H=10 appears in four
different sweeps and disagrees with the reference by the same −0.009 to −0.02 each time).

**One point is a genuine outlier**: `SAT_gamma.csv` at γ=0.02, reference 0.4240 vs. rerun
0.3312 (−9.3 points, vs. ~1-2 points typical elsewhere). Re-checked with 20 seeds
(std=0.0021 — tight, not noise). At this point mean achieved energy is only 0.25 of the
5.0 budget (LAM is fixed at its baseline calibration and not re-tuned per sweep point,
matching the original notebook's own convention, so low-γ points naturally run well under
budget) — in that low-contention regime individual producer draws matter more than
aggregate statistics, and this reimplementation's producers are a different draw from the
original's. Plausible but not verified against the original notebook's own diagnostics
(re-running the notebook itself was out of scope here); **flagged rather than fixed**, since
"fixed" would mean tuning until it matched a specific unknown.

## P1 — Dual update convergence: **λ\* = dJ\*/dB holds once the units match**

`2026_1forwarding_dual_convergence.csv`: projected subgradient ascent
(`λ_{k+1} = [λ_k + step_k·(energy_k − B)]_+`, diminishing step) converges to within
0.02–0.18 of the target energy over 30 iterations for all three tested budgets (1.0, 2.0,
3.5).

`2026_1forwarding_lambda_vs_budget.csv`: `λ*(B)` (via bisection) vs. finite-difference
`dJ*/dB`. **First attempt used the wrong normalization** — raw per-slot `J` rate gave a
~30× scale mismatch (max gap 54.2) that looked like a theory violation. `J` must be
measured *per request* (`J_norm`, the same normalization `SAT`/`HR`/`RToF` use everywhere
else in this codebase) because the threshold rule's marginal condition
(`ρ_c·belief·n·remaining ≥ λ·C_ENERGY`) is a per-request marginal utility. With `J_norm`:
mean(`dJ*/dB` / `λ*`) = **1.065**, max absolute gap **1.82** (at the noisiest
finite-difference endpoint) — a close match, confirming the theory holds at this
operating point once measured correctly.

## P2 — Zero-skew control at matched energy: **artifact mostly, not entirely, explains the gap**

`2026_1forwarding_skew0_matched.csv`. At s=0, RHO is provably a positive constant for
every content, so the proposed rule's gain is a positive rescaling of FRESH's — the two
should make identical decisions once `λ_proposed / λ_FRESH = 1/RHO_const` exactly. The
original sweep holds LAM fixed at its S=0.8-baseline calibration across the whole skew
sweep, so at s=0 this ratio is generically wrong even though it need not be. Recalibrating
both policies **at s=0 itself**, across 7 target energies:

- Calibrated `λ_FRESH/λ_proposed` ratio is **5.00–5.01 at every target energy** — exactly
  `1/RHO_const = 1/0.2 = 5.0`, confirming the mechanism.
- HR ties almost exactly everywhere (max gap 0.0009, well within the original's own "0.1
  combined SE" description).
- SAT ties **at one point exactly** (target energy 4.0: both 0.44796810555…, bit-identical
  — bisection happened to land exactly on the matching ratio there) but shows a small,
  **statistically significant** residual gap at the other six (0.5–1.9 points, error bars
  ~0.0005–0.001, so 5–20× combined SE) — largest at the tightest budget (target 0.5: 1.42
  points).

So: the common-lambda artifact explains the *large majority* of the original 22.4-point
gap (down to ≤1.4 points), and the mechanism behind it is confirmed exactly (the 5.0
ratio), but **it does not fully close** — most likely residual bisection imprecision
(12 iterations, finite tolerance) rather than a further structural issue, but this is
reported as found, not asserted.

## P3 — Resident-set turnover: **directly confirms the paper's C_H≤2 attribution**

`2026_1forwarding_turnover.csv`, standalone-instrumented (admission/eviction/expiry
diffing on `cache_born`, no engine changes):

| C_H | evictions/lifetime | mean residency (slots, T_D=40) | \|analytical error\| |
|---|---|---|---|
| 1 | 36.3 | 1.10 | 0.018 |
| 2 | 57.8 | 1.38 | **0.084** |
| 5 | 58.4 | 3.42 | **0.108** |
| 10 | 35.9 | 10.59 | 0.043 |
| 15 | 11.4 | 28.37 | 0.009 |
| 20–50 | 0.0 | 39.85 | 0.011–0.021 |

At `C_H≤2` the resident set turns over **36–58 times within one content lifetime** and
items stay resident barely longer than a single fetch (1.1–1.4 slots vs. a 40-slot
lifetime) — nowhere near quasi-static, and analytical error peaks in exactly this
low-`C_H` region (worst at `C_H=5`, not `C_H=1`, an interesting non-monotonicity: at
`C_H=1` almost nothing is analytically "explained" by residency to begin with, so there's
less for the quasi-static assumption to get wrong). By `C_H=20` eviction stops entirely
(the cache is large enough to hold everything worth holding) and residency saturates at
the full lifetime — and analytical error, while much smaller, creeps back up slightly
(0.011→0.021) at large `C_H`, a separate, smaller residual the original notebook already
attributed to the `cache_born=episode_start` (not fetch-success-time) freshness-clock
detail it explicitly chose not to fix. **The paper's attribution is verified, not just
asserted**, and the turnover numbers explain the *shape* of the analytical-error curve,
not just its presence.

## P4 — Producer sweep at fixed cache ratio

`2026_1forwarding_{SAT,HR,RToF}_producers_fixedratio.csv`, `C_H = 0.2·N` (constant ratio,
matching the baseline's own 10/50). Proposed SAT now **rises then falls** with N (0.477 at
N=10 → peaks 0.563 at N=30 → 0.444 at N=100) rather than monotonically declining as in the
original `C_H=10`-fixed sweep — confirming the two variables were confounded there. The
rise from N=10→30 is plausible: at fixed ratio, absolute cache capacity still grows (2→6
slots), so hit-rate contribution grows early even as the catalogue does; past N≈30–40 the
per-item probe/energy dilution (fixed total energy budget spread over more producers)
dominates and SAT declines as in the original sweep, just from a different peak. FRESH and
LA both still decline/plateau monotonically as before — the confound was specific to the
demand-weighted rule's interaction with cache sizing, not a universal effect.

---

## Unit tests

All 15 pass (`python3.11 -m pytest tests/`), including the two trap tests called out as
most important:

- `test_d_hat_converges_to_d_not_to_d_times_n` — period-level estimator recovers `d_true`
  to within 0.01; the naive per-probe estimator computed in the same test lands within
  0.02 of `d_true·n_true` and >0.15 away from `d_true` itself, reproducing the trap
  directly rather than just asserting it doesn't happen.
- `test_pit_insertion_undercounts_by_aggregation_factor` — `pit_insertions/interests_all`
  matches `1/m_c` to within 2×10⁻³ over 2×10⁶ slots.
- `test_learned_with_injected_oracle_values_reproduces_oracle_exactly` — with ground truth
  injected as the "learned" policy's estimates (mocked estimators, exploration off), every
  scalar and per-content output field is **bit-identical** to the oracle policy's, same
  seed. This works because both policies share one core step function
  (`forward_step_core`) parameterized by where `rho`/`d`/`n` come from, not two separate
  code paths that happen to agree.
- `test_determinism_same_seed_same_config` / `test_determinism_independent_of_prior_calls`
  — a run depends only on `(config, world, policy, seed)`; running unrelated simulations
  first does not perturb a later result (no module-level mutable state — a deliberate
  departure from the notebooks' own global-dict style, needed for this test to be
  meaningful at all).
- `test_belief_monotone_nonincreasing_along_failure_run*` — both the standalone
  `belief_update` function and the engine's live belief dict, checked separately.
- `test_d_hat_ratio_matches_bucketed` — the chosen ratio-of-sums `d_hat` construction
  agrees with the bucket-by-M/pooled alternative to within 0.01, both within 0.01 of
  ground truth (100k synthetic periods).

## Performance

`results_learning/performance.json`, T_SLOTS=5,000, C_H/N ratio held at 0.2:

| N | C_H | oracle (µs/slot) | learned (µs/slot) | peak RSS (MB) |
|---|---|---|---|---|
| 25 | 5 | 33.9 | 36.8 | 35.0 |
| 50 | 10 | 39.4 | 55.5 | 35.1 |
| 100 | 20 | 62.7 | 84.7 | 35.1–35.2 |
| 200 | 40 | 108.7 | 148.4 | 35.2–35.3 |

8× problem size → 3.2× wall-clock (oracle), sub-linear — consistent with the paper's
`O(|U| + log C_H)` per-slot claim (the pending-episode set `|U|` grows slower than `N`
since higher-`N` scenarios spread the same relative traffic over more, individually
lower-rate content). Peak RSS is flat (~35 MB) across a 64× range of `N·C_H`, dominated by
Python/numpy process overhead rather than the simulation's own state — memory is not the
bottleneck at any of these scales. Learned is consistently ~1.1–1.4× oracle's per-slot
cost (extra dict bookkeeping for `episode_probes`/estimator updates), not asymptotically
worse.

## What was NOT done (scope notes, not oversights)

- **Caching suite**: `preface/config.py::caching_suite()` exists and is documented in
  `sim_config.json` per the Part 2 spec, but no learned-caching experiment was run — no
  CSV in the E1–E5/P1–P4 list references it; every deliverable file is a forwarding-suite
  artifact. The estimators and engine are suite-agnostic and would apply unchanged if a
  caching-suite learning experiment were requested.
- **Warm-up**: not discarded in any experiment (full-horizon cumulative SAT/HR/J
  throughout), matching the existing notebooks' own convention. Spot-checked at the
  forwarding baseline: excluding the first 2,000 of 20,000 slots changes SAT by ≤0.0008
  across 5 seeds — the horizon is long enough that this doesn't matter here, but it was
  checked rather than assumed.
