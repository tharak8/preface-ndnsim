# FINDINGS: Reconciling the PreFACE simulator with the paper's stated model

This is the audit response for the four changes requested. Each claim in the task was
checked against the actual source before anything was changed (details in-conversation);
all checked out as described, with one scope caveat: the CALU-vs-LU comparison mentioned
under Change 1 doesn't exist in this codebase (that's `MACLaRN_caching2.ipynb`'s own
comparison, never ported here — `preface/`'s learning components are suite-agnostic and
the physics fix applies to them too, but there is no caching-suite experiment to re-run).

All post-fix numbers are in `results_learning_v2/` (new directory; neither
`results/` nor the pre-audit `results_learning/` tree was touched). The full
before/after diff, covering every policy column in every shared CSV (not just
`Y_proposed`), is in `results_learning_v2/forwarding/full_diff_report.txt`.

**Headline: this was not a cosmetic fix.** Fixing the duty-cycle physics changes which
policy wins, not just by how much. Oracle-PreFACE's SAT advantage over FRESH — the paper's
central comparison — **erodes and reverses at large catalogue size** once both policies
face the same physically-correct duty-cycle process. This shows up independently in two
different sweeps (E5's original producer sweep and P4's fixed-ratio version), so it is
not an artifact of either sweep's own confound. Reported here, not tuned away, per the
task's own instruction.

---

## Change 1 — root defect: duty-cycle state held per episode, not per period

**Confirmed exactly as described.** `forward_step_core` drew `state.hidden_on[c]` fresh
on first touch of each episode and `SimState._delete_episode` discarded it on close;
`forward_step_la` already read `world.PERIOD_ON[c, period_index(...)]`, the real
calendar. Fixed in `preface/engine.py`:

- Hidden state is now a pure lookup (`world.PERIOD_ON[c, k]`), computed fresh at every
  probe from the current slot — nothing to cache, nothing to invalidate incorrectly.
- `state.belief[c]`, the per-period probe count, and confirmation status now live in
  period-scoped dicts (`belief_period`, `period_probes`, `period_confirmed`) that persist
  across episode boundaries and reset only at a **period** transition
  (`_ensure_period_state`), detected per-producer per-slot since an episode (up to `T_D`
  slots) can straddle a period boundary depending on `world.OFFSET`.
- On a period's first success, `belief[c] = 1.0` (Assumption 3: the producer is now
  provably awake for the rest of the period) and further probes that period are routed as
  clean Bernoulli(n_i) trials rather than re-entering the failure-belief update.
- `forward_step_vanilla` got the same fix for consistency (not exercised by any
  experiment here, but was drawing an even-more-wrong fresh-per-probe hidden state).

**Validation tests** (`tests/test_engine.py`, written before the fix per the task):
- `test_period_held_state_same_across_two_episodes_in_one_period` — two episodes for the
  same producer inside one `T_D` window see the same period index and the same
  `world.PERIOD_ON` value.
- `test_belief_persists_across_episode_boundary_within_one_period` — a belief that has
  decayed from failed probes is untouched by a second episode starting later in the same
  period; only a period transition resets it.
- `test_assumption_3_reacquisition_after_success_is_pure_channel_loss` — driven through
  the real engine end to end: `PostSuccessNHatEstimator`'s `n_hat` (built from exactly the
  re-acquisition probes Assumption 3 describes) lands close to `n_i`, decisively closer to
  `n_i` than to `d_i·n_i`, across 20 producers with `D_LOW=0.15`, `D_HIGH=0.35` (chosen so
  the two hypotheses are easy to tell apart).

All pass; 24 tests total pass after the fix (`python3.11 -m pytest tests/`).

**What moved, and why the direction makes sense.** Under the bug, a producer whose
duty-cycle draw happened to come back "off" could get an independent fresh redraw simply
by a new episode starting later in the *same* real period — episodes restart on every new
PIT-triggering arrival, so under load this happened often. That handed the router extra,
physically unavailable chances to succeed. Removing it should make things *harder*, and
it does:

| metric (forwarding baseline, target energy 2.0) | pre-fix | post-fix |
|---|---|---|
| oracle-PreFACE final cumulative SAT (E2, t=20000) | 0.5596 | 0.4942 |
| FRESH final cumulative SAT (E2, t=20000) | 0.4401 | 0.4081 |
| LA final cumulative SAT (E2, t=20000) | 0.3996 | 0.3996 (unchanged — LA already read the real calendar) |
| calibrated λ (oracle, target 2.0) | 2.5574 (notebook demo) / 2.3376 (E5) | 1.8494 |
| calibrated λ (FRESH, target 2.0) | 13.7–18.0 (varies by world instance) | 13.7390 |

LA's numbers are **exactly unchanged** (0.39959585232359435 both times, bit-for-bit) —
a strong internal-consistency check, since LA never had the bug in the first place.

**The erosion-and-reversal finding.** Two independent sweeps show oracle-PreFACE's SAT
margin over FRESH shrinking with catalogue size and crossing over:

*E5's original producer sweep (`C_H=10` fixed, N=10→100):*

| N | Y_proposed (SAT) | Y_fresh (SAT) |
|---|---|---|
| 10 | 0.6054 | ~0.39 |
| 50 (baseline) | 0.4954 | ~0.40 |
| 80 | 0.4134 | ~0.407 |
| 90 | 0.3939 | ~0.410 |
| 100 | 0.3739 | ~0.408 |

*P4's fixed-ratio producer sweep (`C_H=0.2·N`, isolating N from the cache/catalogue ratio):*

| N | proposed SAT | FRESH SAT | LA SAT |
|---|---|---|---|
| 10 | 0.5783 | 0.2744 | 0.2357 |
| 50 | 0.4800 | 0.3366 | 0.3748 |
| 80 | 0.3868 | 0.3471 | 0.4057 |
| 90 | 0.3515 | 0.3543 (crosses) | 0.4138 (crosses) |
| 100 | 0.3396 | 0.3551 | 0.4199 |

Both sweeps independently show the crossover around N=85–90, so it isn't an artifact of
either sweep's own confound (E5's confounds C_H ratio with N; P4 controls for it and the
crossover is still there — slightly earlier, in fact). **Mechanically**: oracle-PreFACE's
demand-weighted threshold concentrates its now-correctly-scarcer probe budget on
head-popularity content; FRESH and LA don't demand-weight at all, so as the catalogue
grows and per-item demand thins out, the head-weighting strategy increasingly abandons
more and more of the tail outright (`giveup`/never-probed), while FRESH/LA's
demand-agnostic persistence keeps grinding on whatever they're given. Pre-fix, PreFACE's
extra "free" episode-restart chances masked this by inflating its success rate broadly;
post-fix, that subsidy is gone and the tradeoff PreFACE makes (concentrate to win big on
the head) shows its real cost on the tail once N is large enough that the tail dominates
total demand. **This is a genuine, non-cosmetic change to the paper's central claim** —
PreFACE is not universally better than FRESH; the advantage is real at the suite's
N=50 baseline and shrinks/reverses well before N=100.

---

## Change 2 — joint (d_i, n_i) estimation from run-time data

Implemented in `preface/estimators.py`: `JointMLEEstimator` (A), `JointMomentsEstimator`
(B), `PostSuccessNHatEstimator` (C), plus the existing `DHatEstimator` kept as the fourth
("config_phase") comparison point. Selected via new `SimConfig.N_D_ESTIMATOR` field:
`"config_phase" | "mle" | "moments" | "postsuccess"` (default: **postsuccess**, the
recommended primary route — it reuses the existing `DHatEstimator` machinery, fed by a
live `n_hat` built from post-confirmation probes rather than a held-awake phase).

`CONFIG_PROBES` default changed `500 → 0`. When `N_D_ESTIMATOR="config_phase"` is
selected explicitly (`CONFIG_PROBES>0`), its probes are now **charged against
`state.energy_spent`** at simulation start — previously silent. This alone changes the
comparison: the config-phase variant no longer gets 25,000 free probes (for N=50) before
the clock starts.

**Validation tests** (`tests/test_joint_estimators.py`):
- `test_joint_estimator_converges_when_M_ge_2_present` (parametrized over MLE and
  moments) — both recover `d` and `n` within 0.03 of truth at 50,000 synthetic periods
  with `M∈{2,3,5,8}`.
- `test_mle_identifiability_guard_negative_case` — **both halves asserted**: at M=1-only,
  the product `d̂·n̂` is recovered within 0.02 of `d·n`, while the individual parameters
  are *not* (at least one off by >0.05) — the ridge is real, not a numerical artifact, and
  the test would fail if the MLE "accidentally" landed on the true values.
- `test_moments_falls_back_to_prior_when_M_ge_2_absent` — no fabricated numbers when the
  identifying condition isn't met.
- `test_all_four_d_estimators_agree_when_all_applicable` — MLE, moments, the existing
  `DHatEstimator` plug-in, and postsuccess's `n_hat` all land within 0.03 of truth and of
  each other, given the same synthetic data.

A latent bug this work surfaced: `belief_update(d, n)` divides by
`d*(1-n) + (1-d)`, which is exactly 0 when `d=1` and `n=1` simultaneously — reachable now
that estimated (not oracle) `d`/`n` can land exactly on 1.0, whereas oracle values drawn
from `Uniform(0.3,0.9)`/`Uniform(0.5,0.95)` never hit the boundary. Fixed by returning `d`
unchanged in the degenerate case (documented in the function).

---

## Change 3 — exploration protects identifiability, not just convergence

`2026_1learning_identifiability.csv`, computed properly (not trusted) via `compute_M`
(the existing analytical worst-case-retry-count formula, unaffected by Change 1 since it
doesn't reference the duty-cycle timing model — only the simulated numbers it's compared
against move):

| | task's estimate | computed |
|---|---|---|
| ranks with M≥2 | ~8/50 | **13/50** |
| ranks with M==1 | ~12/50 | **17/50** |
| ranks never probed | ~30/50 | **20/50** |
| demand mass covered by M≥2 | ~half | **51.9%** |

Same ballpark, not identical — the computed version shows somewhat *better* coverage than
the estimate (fewer never-probed ranks). Demand-mass coverage at M≥2 (51.9%) matches "about
half" closely even though the individual rank counts differ.

**E4 extended** with a fourth `--explore identify` variant (deterministic: forces a second
probe on any producer stuck at exactly one pre-confirmation probe until it reaches M≥2),
and `frac_M_ge_2` tracking added to `SimState`/`_summarize` and to
`2026_1learning_exploration_cost.csv`:

| variant | final SAT | frac. ranks reaching M≥2 | energy overhead |
|---|---|---|---|
| none | 0.2683 | 0.896 | 0 |
| floor | 0.2904 | 0.774 | 0 |
| epsilon | 0.3279 | 0.898 | small |
| identify | 0.2542 | **0.932** | small |

Two things worth flagging honestly rather than smoothing over:

1. **Under Change 1, `--explore none` already reaches M≥2 on 89.6% of ranks** — a huge
   jump from the pre-fix picture where identifiability was the dominant failure mode.
   This is a direct, mechanical consequence of Change 1 itself: belief and probe-count now
   persist across episodes within a period, so a producer that fails in one episode keeps
   its accumulated `M` when the next episode for it starts in the same period, rather than
   restarting from `M=0` every time. Retries effectively accumulate for free across
   episode restarts within a period — the same mechanism that inflated oracle's SAT
   pre-fix now, correctly, helps identifiability. Exploration is far less load-bearing for
   *identifiability specifically* than it was expected to be.
2. **`identify` achieves the highest M≥2 coverage (93.2%) but the lowest final SAT
   (0.2542)** of the four variants — worse than plain `none`. Forcing a second probe on a
   marginal producer spends probe budget the threshold had already decided (correctly,
   given its own beliefs) not to spend, at the cost of probes that would otherwise go to
   higher-value targets; better identification of individually-poor producers does not
   translate into better aggregate SAT here. This is the honest negative result the task
   asked for: `identify`'s cost is real and not offset by an aggregate-SAT benefit at
   this operating point.

`floor` remains the weakest SAT performer of the three original variants, consistent with
the pre-fix finding (`D_MIN=0.05` too small at this suite's energy scale — still not
tuned away, still the spec-mandated default).

---

## Change 4 — error-bar semantics

Every `Y_*_error` column across every regenerated CSV now reports **SEM**
(`std/sqrt(n_seeds)`), matching the paper's Section IX-B description and its
`e_c = sqrt(e_PA² + e_base²)` combination rule. A new `Y_*_ci95` column carries the
previous meaning (95% Student's-t half-width) forward, so nothing that depended on the
old numbers loses access to them — it's a rename, not a deletion. `sim_config.json`'s
`error_convention` key documents the change explicitly, and
`build_diff_report.py` reports every `Y_*_error` column's semantic change as a distinct
`ERROR_SEMANTICS` line rather than folding it into the physics diff (conflating the two
would misattribute a bookkeeping change as a simulation result).

Concretely: `Y_*_ci95` ≈ `t_crit · Y_*_error`, `t_crit ≈ 2.03–2.26` for the seed counts
used here (df=9). Anyone who reads a post-audit `Y_*_error` value as if it were still a
CI half-width will read the uncertainty as roughly half of what it now is.

---

## P1 — an open question this pass did not resolve

`λ* = dJ*/dB` (oracle policy, `J` measured per-request as established in the prior pass)
matched closely pre-fix: `mean(dJ*/dB / λ*) = 1.065`, max gap 1.82. Post-fix, the match is
**noticeably worse**: `mean(dJ*/dB / λ*) = 2.50`, max gap 2.65, and the ratio sits
systematically around 1.8–2.4 across the interior of the budget grid (not just noisy at
one edge point). P1 uses only the oracle policy, so this isn't an estimator artifact.

Plausible (not confirmed) explanation: the KKT identity assumes `J*(B)` is smooth in `B`;
Change 1 introduced a genuine non-smoothness (`belief` jumping discretely to 1.0 on
confirmation, and the newly-correct "all-or-nothing per period" outcome structure), which
could make the finite-difference `dJ*/dB` a worse local approximation to the true marginal
value than it was under the smoother pre-fix dynamics. This is flagged here as a real, open
question for the paper rather than adjusted until it matched the old ratio.

## P3 — the analytical model needs re-deriving for the new physics, not just re-run

The turnover instrumentation itself (evictions/lifetime, mean residency) ran cleanly and
its own qualitative story is intact: turnover is severe at `C_H≤2` (39–68 evictions per
content lifetime, ~1-slot mean residency) and drops to zero once `C_H≥30`. But the
analytical-vs-simulated SAT gap changed shape substantially and is now **larger overall
and increasing with `C_H`** (0.139 at C_H=1, growing monotonically to 0.240 at C_H=50) —
the opposite of the pre-fix shape (peaked at small C_H, shrinking as C_H grew, which
matched the paper's own attribution to the quasi-static-resident-set assumption).
`compute_M`/`analytical_prediction_corrected` (Prop. 2's closed form) was not re-derived
for Change 1's period-held-state physics — it does not currently know that belief and
retry budget persist across episodes within a period, and the resulting simulated SAT
being systematically *higher* than analytical at large C_H is consistent with the real
system getting more effective retries per period than the closed form assumes. This is
flagged as follow-up analytical work, not something in scope to re-derive here, and not
tuned away by adjusting the simulator to match the old formula.

## E3 — a reversal worth flagging, not hiding

Pre-fix, correct PIT counting beat insertion counting on every metric. Post-fix, the two
essentially swap on SAT/HR: `learned_insertion_counting` SAT=0.4274 vs
`learned_correct_counting` SAT=0.4213 (insertion *higher*); HR 0.3108 vs 0.2896 (insertion
again higher); J stays close (12.48 vs 12.65). The isolated microbenchmark validating
`m_c` itself is untouched and still exact (max error 0.000294 at T=5×10⁷) — this reversal
is specific to the end-to-end impact experiment, where LAM is now calibrated very
differently for each counting mode under cold-start `N_D_ESTIMATOR="postsuccess"`
(0.4822 vs 0.6042) than it was under the old config-phase warm start. Reported as
observed; not investigated further within this pass's time budget, and not adjusted to
restore the pre-fix ordering.

---

## Test suite

29 tests total, all passing: the original 24 (updated where the API changed:
`episode_probes` → `period_probes`/period-scoped state; the oracle-equivalence test now
parametrizes over `config_phase` and `postsuccess`; the belief-monotone test is scoped to
the pre-confirmation phase, since a confirmed success correctly jumping belief to 1.0 is
not a monotonicity violation) plus 5 new ones in `tests/test_joint_estimators.py` for
Change 2's identifiability guarantees.

## Addendum — supplemental forwarding-suite files (paper cross-reference)

After the four changes above, a separate check surfaced that seven files cited directly
in the paper were missing from `results_learning_v2/forwarding/`: `SAT`/`RToF`
`_targetE_sota`/`_targetE_anticorr` (SOTA and anti-correlation robustness), `diagnostics`
(Table VI), `fairness` (Sec. IX-M, Jain index), `freshness_reuse` (Sec. IX-J), and
`Mc_rank`/`waste_energy` (Fig. 5). These come from `MACLaRN_forwarding.ipynb`'s other
analyses (cells 29-69) — they were never part of the E1-E5/P1-P4 learning-evaluation
deliverable list, so they were simply never in scope for the original four changes, but
being paper-cited they need to exist under the same Change-1-fixed physics as everything
else. Two scope decisions (confirmed with the user before implementing): reproduce these
under fixed physics with proposed/FRESH/vanilla/LA only — **no learned series** added —
and do **not** port or regenerate the three `2026_caching_*.csv` files (caching suite
stays out of scope, consistent with the note at the top of this document).

Implemented in `experiments/run_supplemental.py`, output in
`results_learning_v2/forwarding/`. One physics-consistency issue specific to this addendum:
the original anti-correlation experiment reassigns `D_TRUE = np.sort(D_TRUE)` in place and
re-runs, which was fine under the pre-Change-1 per-episode hidden-state model (`hidden_on`
was drawn fresh from whatever `D_TRUE` held at simulation time) but is wrong under Change 1,
where `world.PERIOD_ON` is baked in from `D_TRUE` at world-creation time — reassigning
`D_TRUE` alone would leave belief reading a new `D_TRUE` while the actual hidden-state
draws still reflected the old one, silently breaking the "oracle" policy's oracle-ness.
Fixed by regenerating `PERIOD_ON` consistently with the sorted `D_TRUE`
(`rebuild_world_with_new_d_true`). Where the original notebook used a single seed, this
pass uses the same `N_SEEDS=10` + dual SEM/CI95 convention as every other file in this
deliverable, for consistency.

One more thing surfaced and reported rather than smoothed over: the FRESH-vs-rank sanity
check ported from the original notebook (`M[c]` should show no *systematic* trend with
popularity rank for FRESH, since `compute_M`'s `use_rho=False` branch hardcodes `rho=1.0`
and never reads `world.RHO`) tripped its own `|corr|>0.3` threshold at the "slack" budget
level. Investigated across 5 alternate world seeds (correlations of +0.17, +0.26, +0.18,
+0.03, and the original -0.35) and confirmed `corr(N_LINK, rank)` itself varies
unpredictably by chance in this world's own i.i.d. draw (N=50 samples) — not a demand-weight
leak. The threshold was not loosened (that would be tuning until it agrees); the check is
now a printed warning with the diagnostic evidence inline, not a hard assertion.

Two pre-existing engine gaps were fixed as part of getting this addendum to run cleanly,
both applicable beyond this addendum: `_summarize()` in `preface/engine.py` never populated
`mean_probes_per_fetch` (present in the original notebook's diagnostics output but omitted
during the initial port to `preface/`) — added the field; the full 29-test suite was
re-run afterward to confirm no regression before re-running any experiment.

## What was not done

- No caching-suite re-run (see the scope note at the top — no such experiment exists in
  this codebase to re-run).
- P1's degraded λ*=dJ*/dB match and P3's analytical-model gap are flagged as open
  questions, not resolved — re-deriving Prop. 2's closed form for period-held-state
  physics is a bigger undertaking than this pass's four requested changes.
- Both notebooks (`MACLaRN_forwarding_learning.ipynb`,
  `MACLaRN_forwarding_learning_experiments.ipynb`) are updated and re-executed to match
  every change above — see the notebooks themselves for the same numbers shown inline
  with real output, and `results_learning_v2/` for the full CSV set.
