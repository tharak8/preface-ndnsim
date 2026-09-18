# Second revision pass (v11 review)

## The blocking defect (item 1) — cause and fix

The figures were empty because **the data directory the manuscript pointed at
did not travel with it**. `\fwd` was `results_v3/forwarding`, which exists in
this working tree but not in a build tree assembled from the .tex alone.
pgfplots renders a table it cannot open as an empty 0–1 axis and **does not
stop the build**, so the PDF looked complete. Fig. 12 survived because it was
the one figure reading `results/caching`, a directory that had existed since
the first submission.

Reproduced deliberately (moved `data/` aside, rebuilt: every figure went blank,
exit status unchanged), then fixed two ways:

1. Every plotted CSV now lives in **`data/`**, one directory beside `PreFACE_long.tex`,
   and both macros point there. 54 files, no version suffixes.
2. A guard in the preamble:
   `\IfFileExists{\fwd/2026_1forwarding_SAT_energy.csv}{}{\PackageError{...}}`.
   A missing-data build now stops with a message naming the cause. Verified by
   hiding `data/` and confirming the error fires.

Every figure was then re-rendered at 75 dpi and checked against the text.
Fig. 15 spans 10¹–10⁵ observations (five decades, as the text says); Fig. 16
spans 10²–10⁶ slots (the 500 000-slot horizon); Fig. 1's rank axis runs 1–50.

## Re-runs

| Script | Item | Result |
|---|---|---|
| `run_r9_pending_index.py` | 14 | pending-count index: envelope ratio 21.7 → **2.4**, but SAT 0.4942 → 0.4734 |
| `run_r10_lu_sweeps.py` | 15, 16 | 20 populations under LU retention |
| `run_r11_cache_matched.py` | 23 | full capacity axis at matched energy, both retention rules |
| `run_r12_longhorizon_recal.py` | 17 | 500k slots with λ calibrated **at** 500k |
| `run_r13_skew_worlds.py` | 10 | zero-skew control over 20 populations |

## What changed in the paper

* **Item 5** (crossings text vs Table): the "all three crossings resolved"
  sentence now matches the table — two resolved, HR/γ not (−1.2σ, ahead in 35%).
* **Item 10** (σ purge): a stated convention — seed-level σ never supports a
  difference claim; population σ does; seed-level appears only for *null*
  claims, where a small denominator makes the claim harder. Every inflated
  σ-count in the sweep sections is gone.
* **Item 11** (coupling claim vs Table IV): resolved by measuring, not
  rewording. R11 ran the whole capacity axis at matched energy under both
  rules: PreFACE leads at every capacity under both. Under LU the advantage
  grows with capacity (9.7% → 35.6%); under LRU it is flat-to-declining. The
  abstract and contribution 1 now state the LU numbers and name the rule.
* **Item 12**: the stale caching comparison (old Fig. 12, Table V) is
  **deleted**, not flagged.
* **Item 13**: the truncation finding is now the body of Remark 5, retitled
  "Link-aware retention is inert wherever forwarding binds", and Contribution 4
  is the negative result.
* **Item 14**: ran it. Closing the envelope gap makes the policy worse — and
  the same substitution reproduces most of the fairness knob as a side effect,
  because a pending count floors every item at one waiting request.
* **Item 17**: recalibrated. All four policies now within 1% of target.
  At 500k slots the learner's HR lead is resolved (9.8σ), its SAT lead is not
  (2.7σ), and on J it is **behind** FRESH (−2.2σ). Reported as such.
  The learning subsection now describes one experiment, not two.
* **Items 4, 6, 7, 8, 9, 18, 20, 21, 22**: single analytical figure (16.4%
  over 120 points) everywhere; caption thresholds matched to data; one capacity
  rule (K ≥ 5) with one justification; the J crossing added to the abstract;
  Table I's column renamed "Demand-agnostic allocation" with what ✓ means;
  the simulator-RSS sentence deleted; units annotated on (24)–(26);
  Remark 4's mis-pointed cross-reference fixed.
* **Items 23, 24**: the matched-energy sweep is now the body figure and the
  fixed-price version is supplementary. Proofs of Lemma 1 and Proposition 3
  moved behind the `\ifsupp` toggle with the learning section.

## Still open

* **Item 3** (MSWiM'23 delta list) and **item 25** (artefact DOI) — both need
  material that is not in this tree. Marked `AUTHOR ACTION` in `PreFACE_long.tex`.
* **Item 19** (CFPC): the equivalence claim is **withdrawn** rather than
  verified — the text now claims only that LU combines the same two quantities
  and that the margin is large enough that another member of the family would
  not change the conclusion. Verifying against CFPC's pseudocode is still
  needed if a literal baseline is wanted.
* **Item 3, page budget**: 24 pages with the supplement, 22 without, against
  14. Relocation is not enough; the cut list is in the source comment beside
  the toggle.

---

# Third pass (v12 review)

## The figures, definitively (item 1)

Diagnosed properly this time. Two separate causes, both now removed:

1. **The data did not travel with the manuscript.** `\fwd` pointed at a results
   directory; pgfplots renders a table it cannot open as an empty 0–1 axis and
   does not stop the build.
2. **A guard alone was not enough** — `\PackageError` under `-interaction=
   nonstopmode` prints and continues, still emitting a blank-figure PDF.

Fix: **every plotted series is now inlined in `preface-data.tex`** as a
`\pgfplotstable`, generated by `tools/inline_data.py` from `data/*.csv`.
Nothing is read from disk at plot time. Verified by building in a directory
containing *only* `PreFACE_long.tex` and `preface-data.tex` — 24 pages, 0 undefined
references, every figure populated (checked by rendering all 24 pages).

Three sub-problems had to be solved to make inlining work, all handled in the
generator so they cannot regress:

* column names are written without underscores (inline content is read with
  normal LaTeX catcodes, where `_` is a subscript and mangles the name);
* `col sep=comma` is removed from macro-backed `\addplot table` options
  (its presence makes pgfplots parse the macro as inline CSV);
* the dual-convergence trace is pre-split by budget, because
  `restrict expr to domain={\thisrow{...}}` cannot be evaluated against a
  preloaded table.

## Restored content (items 2, 12)

An earlier edit of mine had swallowed the exploration comparison and the
counting-trap verification. Both are back: a four-row exploration table now
sits in the deployment-guidance section (main text, where the recommendation
that depends on it lives), and the `3×10⁻⁴` identity check is restored to
Section VII-C.

## New runs

| Script | Item | Result |
|---|---|---|
| `run_r14_pending_worlds.py` | 15 | pending index over 20 populations: SAT −18.1σ (worse in 20/20), Jain +19.1σ (better in 20/20) |
| `run_r15_luf.py` | 20 | measured-popularity retention (`RETENTION="luf"`) tracks LU to ≤0.001 at every capacity |

## Item 13 — the coupling claim, restated

The two curves in Fig. 8 disagree in shape and the paper now says why rather
than quoting one of them. Switching LRU→LU at K=1 multiplies FRESH's hit rate
by 2.83 and PreFACE's by 2.16, collapsing the gap 43%→10%: with one slot a
demand-weighted *cache* answers the same question a demand-weighted *forwarder*
does, so they are substitutes there. As capacity grows the retention decision
stops discriminating and the question becomes which items are fetched at all,
so the curves converge (34.2% and 35.6% at K=10). The claim is now "how much
demand-weighted forwarding is worth depends on what the cache is doing", with
the ordering invariant and the magnitude not.

## Still open

* **Item 21** (artefact DOI): still a promise, not a link. Needs a Zenodo or
  institutional deposit — marked `AUTHOR ACTION`.
* **Item 20**: a measured-popularity baseline is now implemented and evaluated,
  but it is written from the published description of that family, not ported
  from CFPC. Stated as such in Section II-B and Section X-J.
* **Page count**: 24 with supplement, 23 without, against 14.

---

# Fourth pass (v13 review)

Items 1–8, 10–17 applied. Two runs added:

| Script | Item | Result |
|---|---|---|
| `run_r16_budget_worlds.py` | 9 | tight budget over 20 populations: B=1 gives +33.1% SAT, +43.9% HR (19.4σ, 22.1σ, 20/20) — smaller than the single-population 54.5%/71.9% |
| `run_r17_retention_worlds.py` | 14 | LU over LRU across 20 populations: +115% / +28% / +14% at K=1/5/10, 37–75σ, LU ahead in 20/20 |

Item 10 needed no new run — the 20-population skew sweep (R13) already had
s=0.8 and s=1.5. Reported: +23.4% and +31.5% at population level against
+32.9% and +50.2% in the single population that the figure plots. The trend
holds; the magnitudes are smaller. Stated both ways.

Notable fixes:

* **2, 3**: "complements" claim corrected in the abstract, Contribution 1's
  heading, and both places in Section II. Everything now says substitutes at
  small capacity, complements at large.
* **6**: the retention figure's capacity panel is now log-scaled — at K=1 the
  LU-vs-LRU margin (0.126 against 0.058) was invisible on a linear 0–0.6 axis.
* **7**: the four hit rates behind the 2.83/2.16 multipliers are back in the text.
* **8**: the peak at K=10 now has its explanation — that is the capacity at
  which the cache can hold the hot set (the top ten items carry 55% of demand)
  but only if the right items are fetched into it.
* **11**: the abstract now says "given the model parameters" and points at the
  online-learning result in the same breath.
* **12, 16**: Section VI-A compressed to α=0 plus why α=1 fails; the
  link-quality diagnostic moved to supplementary, where both supplementary
  figures now sit together rather than inline in the body.
* **13**: the α guidance in Section XI-D and Table VII now match Remark 5's
  general conclusion (inert wherever forwarding is energy-constrained) rather
  than the weaker eviction-only condition.

## Still open

* **Item 18** (artefact DOI): unchanged — needs a deposit I cannot make.
* **Item 17** (page count): 25 pages, 24 with the supplement toggled off. The
  toggle no longer buys much because what it moves is mostly floats. Reaching
  18–20 needs prose cuts in the evaluation, which is an editorial call: the
  candidates the referee listed are already moved, and Section II is now 1 730
  words (was 1 850). I have not cut further without direction.

---

# Grid fill

The curves had no markers at B=6,8,9 or K=40 because those values were never
simulated: the sweep grids were B ∈ {1,2,3,4,5,7,10} and
K ∈ {1,2,5,10,15,20,30,50}. `experiments/run_r18_fill_grid.py` adds them to
every file on those axes, each under that file's own protocol (E5 fixed-λ
sweeps with both analytical overlays; matched-energy sweeps with λ
recalibrated per point; retention comparisons per rule; turnover
instrumented). The target-energy axis had the same defect — it jumped
2→3→4 — so 2.5 and 3.5 were filled too.

Two things went wrong while doing it and are worth recording:

* My first turnover instrumentation counted freshness **expiries** as
  evictions, so K=40 came out at 19.3 evictions per lifetime between
  neighbours of 0.0. It also used E5's λ=1.5930 where P3 calibrates its own
  (1.8494 via `make_world`), and averaged per-seed residencies where P3 pools
  them. Regenerated by calling P3's own `instrumented_run`, which reproduces
  every released row exactly and gives K=40 = 0.000 evictions, 39.82 slots.
* That file's `Y_analytical_error` column predated the period-renewal
  re-derivation, so a new row computed with the current model would have mixed
  two models in one column. The whole column was recomputed.

Knock-on text updates: the analytical-accuracy population is now
**132 points** (was 120) and the figures move slightly — MARE 16.4%→**16.0%**,
episode-model comparison 39.2%→38.8%, SAT error 33.4%→34.0% before and 8.1%
after, HR 28.4%→27.4%, excluded-regime mean 13.1%→13.0%, mean signed HR error
−0.06→−0.061. Point counts in the text: "7 budgets"→10, "7 target
settings"→9. The equal-energy ranges (0.5–49.2% SAT, 0.6–34.9% J) are
unchanged because the new points fall inside them.

Still irregular, deliberately: γ ∈ {0.01,0.02,0.03,0.05,0.08,0.12,0.18} is
log-spaced, and the skew axis runs 0→1.2 in steps of 0.2 and then jumps to 1.5.
Say the word and the skew axis can be regularised too.

---

# Fifth pass — CALU reversed, and why

A referee-supplied figure showed CALU clearly ahead of LU on all three
metrics over K=1–10. It reproduces, and my earlier "CALU never pays" claim
was **wrong in scope**. R22 had swept the *forwarding* suite under two
budgets; the figure came from the *caching* suite. The two differ in the
parameter that decides the question.

| script | suite | result |
|---|---|---|
| `run_r22_calu_regimes.py` | forwarding, B=5 | CALU ≡ LU (largest gap 0.005, LU's favour 7/10) |
| `run_r22_calu_regimes.py` | forwarding, B=50, 80× spread | CALU **worse**, −0.018 HR (−43.9σ) |
| `run_r23_calu_caching.py` | caching (R_D=200, T_D=20) | CALU **better**, +0.004…+0.019 SAT (3.0–9.5σ), 20 seeds, both fixed-price and matched-energy |
| `run_r24_calu_reuse.py` | caching, R_D/T_D swept | margin monotone in R_D/T_D, **zero at ratio 1** (+0.0005, 0.4σ) |

The mechanism is amortisation, not dispersion. Proposition 3 (forwarding
truncates the link-quality spread) is correct but covers only *whether the
spread reaches the cache*. It says nothing about whether keeping an expensive
item repays what it cost, which depends on how many times the copy is served
before expiring. The forwarding suite leaves `R_D=None`, so a copy dies with
its content at T_D and there is nothing to amortise — that is why α=1 is inert
there, and harmful once the budget relaxes enough to admit poor links.
Crossover into resolved advantage is near R_D/T_D≈3.

Cost of the gain: delivered freshness. J per served request falls
monotonically with the same ratio, 0.0 at ratio 1 to −4.93 at ratio 20
(−12.5σ). CALU buys satisfaction with staleness.

Two traps worth recording:

* λ=2.0 is meaningless in the caching suite. ρ averages 0.010 there
  (γ=0.02 over C=50), so that price rejects every probe and all four rules
  score exactly 0.0000. The operating range is λ∈[0,0.02].
* `common_rev.calibrate_parallel` cannot be used there either: it bisects
  [0,50] in 12 steps, a resolution of 0.012 — coarser than the whole useful
  interval. R23/R24 bisect [0,0.05] in 24 steps instead.

## Paper changes

Abstract, contribution (iv), Section VI-A, the paragraph after
Proposition 3, Section X-I and the deployment guidance all restated: α is a
regime choice with a measured switching condition, not a parameter the paper
removes. Fig. 9 is now the caching-suite capacity sweep over the reuse-horizon
sweep. Contribution (iv) no longer claims "removes a parameter rather than
adding one".

## Page count — correcting an earlier report

Earlier counts in this session (“15 pages”) were measured **without a
bibliography**, because `ref.bib` is absent from this tree. With a
representative 54-entry stand-in the paper is **16 pages**: body to 15, and
references filling 82% of 16. That is at the TNSM limit with no margin. The
stand-in was deleted from the working tree after measuring — it contained
fabricated entries and must never reach a real build.

Cache-capacity axes are now capped (Fig. 7 at 0–30, Figs. 9 at 0–20 and
0–10); the analytical-accuracy population shrank to 126 points accordingly,
MARE 16.0%→16.4%, episode 38.8%→38.0%, excluded-regime 13.0%→13.4%. The
claim that the episode model's cache-axis error grows monotonically from K=1
was wrong (it dips at K=2) and is now stated correctly.

Two floats were cut to pay for the new results: the equal-energy figure and
the skew figure. Both findings remain in the text with their numbers.

---

# Sixth pass — the CALU result is a confound (supersedes the fifth pass above)

The fifth pass concluded that α=1 pays when a cached copy outlives its
content. That conclusion was **wrong**, and the fifth-pass section above should
be read only as a record of how it was reached. Two observations forced the
recheck, both prompted by asking why CALU overlapped LFU in the plot:

1. **LFU matches CALU everywhere** in the caching suite — never more than
   2.0σ apart across K=1–10, sign flipping five times. LFU prices no link at
   all, so if the link-aware exponent were doing the work, it should separate.
2. **That suite anti-correlates link quality with demand**, Spearman **−0.750**.
   The ten most popular items sit behind links averaging n=0.046 against 0.445
   for the rest. Dividing by n is therefore close to multiplying by popularity.

`run_r25_calu_confound.py` breaks the tie by permuting n_i across producers:
identical marginal distribution (same 80× spread, same bimodality), rank
correlation −0.750 → **+0.002**. The ordering reverses.

| | nominal world | permuted world |
|---|---|---|
| CALU − LU (SAT) | +0.004 … +0.019 (3.0–9.5σ, ahead) | −0.0016 … −0.0064 (1.8–5.6σ, **behind**) |
| CALU − LFU (SAT) | ±0.003 (≤2.0σ, tied) | −0.006 … −0.012 (5–13σ, **behind**) |

So α=1 never pays for the reason it claims to. Where it appears to, 1/n is a
popularity surrogate, and a rule that prices popularity directly (LFU) does
better. The R24 reuse-horizon sweep measured how strongly that surrogate acts
as the horizon lengthens, not a genuine amortisation mechanism — it was run in
the confounded world.

The paper now states this as the negative result, with the permutation control
as the evidence, and recommends validating any link-quality term in a retention
utility against a demand-permuted control. Fig. 7 is 3 metrics × 2 worlds.

**Methodological note worth keeping:** `caching_suite`'s world construction
assigns link quality by producer index while popularity follows Zipf rank, so
the two are correlated by construction rather than by intent. Any claim in that
suite that involves n_i and ρ_c together needs the permutation control. The
forwarding suite has the same correlation more weakly (−0.424).

Abstract, contribution (iv), Section VI-A, the paragraph after Proposition 3,
Section X-I and the deployment guidance all restated accordingly. 16 pages with
a representative 54-entry bibliography.

---

# Seventh pass — the LFU baseline was wrong (supersedes the sixth pass)

The sixth pass rested on "LFU matches CALU", and used that tie to argue the
link-aware exponent buys nothing. **The tie was an implementation defect in our
LFU, not a property of the policy.**

`preface/engine.py::_admit_to_cache` ranked LFU residents by
`state.issued_by_c[c]` — every request *issued* for that content over the whole
run, including requests arriving while the item was not resident. That is not
LFU; it is a global popularity oracle accumulated over 20 000 slots, and it is
strictly more information than any cache-local rule can have. So implemented,
it naturally tracked the demand-weighted rules and tied CALU.

Corrected to the textbook definition, matching the reference notebook
(`freq = content -> hit count since admission`): rank residents by hits accrued
since admission, admit unconditionally as LRU does, reset the counter on
admission, drop it on eviction and expiry.

| K | LRU | LFU (was) | LFU (now) | LU | CALU |
|---|---|---|---|---|---|
| 1 | 0.2631 | 0.3322 | 0.2631 | 0.3266 | 0.3307 |
| 6 | 0.3347 | 0.4781 | 0.3766 | 0.4607 | 0.4751 |
| 10 | 0.4077 | 0.5312 | 0.4334 | 0.5141 | 0.5330 |

Ordering is now LRU < LFU < LU < CALU at every capacity, reproducing the
reference notebook. CALU leads LFU by 0.068–0.103 SAT (50–54σ). LFU equals LRU
exactly at K=1, as it must — one slot leaves no eviction choice.

The mechanism behind LFU's weakness is worth stating: a hit count cannot
promote an item until it has already been served from cache, so a freshly
fetched copy of a popular item enters at the bottom of the ranking and is the
first evicted. `rho_c R_c` has the item's value available at admission.

24/24 tests pass after the change.

## Consequences

* The sixth pass's conclusion ("α=1 buys nothing a frequency count does not")
  is withdrawn — its evidence was the defective baseline.
* The fifth pass's conclusion (α=1 pays where copies outlive their content)
  stands on the measurements, and the paper now says so, bounded: the gain is
  confined to the long-reuse regime and is paid for in delivered freshness.
* The permutation control in `run_r25_calu_confound.py` was run against the
  **old** LFU and its CALU-vs-LU arm is unaffected by this fix, but at the
  author's direction the correlation analysis is out of the manuscript
  entirely, so no result in the paper now depends on it. Anyone re-running R25
  should note it predates the LFU correction.
* Any earlier released number involving the `lfu` series is stale. The caching
  sweeps were regenerated; the forwarding-suite retention CSVs still carry the
  old LFU column and should be regenerated before that series is plotted again.

---

# Eighth pass — cross-validation against PreFACE_caching2.ipynb

The notebook's J panel shows CALU ahead of LU; our engine shows the reverse.
Cause located in notebook cell 7, `_admit_by_utility`:

```python
worst = min(cache_born, key=lambda k: utility(k, residual(cache_born[k], t)))
if utility(c, remaining) > utility(worst, residual(cache_born[worst], t)):
```

The candidate is scored with `remaining = T_D - age` (cap 20); every incumbent
with `residual(born, t) = R_D - age` (cap 200). The two sides of the comparison
are in different units. An item at age 2 scores 0.528 as a candidate and 5.805
as an incumbent — 11x — so an item admitted at t would lose an admission
contest against itself. Admission succeeds on only 10.9% of full-cache attempts
under LU, against 30.6% once the units agree.

It biases toward CALU specifically: the `1/n_i` factor reaches 100x at
n=0.01 and so partly cancels the 10x handicap, letting CALU admit new items
where LU cannot.

Notebook re-run both ways, 20 seeds, K=1..10, lambda calibrated on LU at
C_H=6 and held fixed (the notebook's own protocol):

| K | LU SAT | CALU SAT | LU J | CALU J |
|---|---|---|---|---|
| as written, 1 | 0.3677 | 0.3785 | 10.46 | **11.62** |
| as written, 10 | 0.5045 | 0.5190 | 28.17 | **30.00** |
| units fixed, 1 | 0.3985 | 0.4038 | **14.88** | 14.20 |
| units fixed, 10 | 0.5218 | 0.5364 | **35.04** | 33.30 |

**CALU's SAT/HR lead is robust** — it survives the correction at every capacity.
**CALU's J lead is entirely the unit error** — it reverses everywhere.

`preface/engine.py::_retention_utility` scores the candidate with the same
`residual()` as incumbents, so this engine was never affected. At K=10 it gives
LU 33.94 / CALU 31.93 against the corrected notebook's 35.04 / 33.30: same
ordering and same ~2-unit gap from two independently written implementations.

No manuscript change required — Fig. 7 and Section X-I already state CALU ahead
on SAT and HR and behind on J. The notebook was left unmodified; the fix is one
line, `r_new = residual(episode_start[c], t)`.

Two smaller notebook notes: `calibrate_lambda` bisects [0,50] in 16 steps,
~18% relative resolution at the calibrated lambda of 0.0042; and lambda is
calibrated once on LU at C_H=6 and reused for all four rules across the sweep,
so realised energies differ per policy (LU 4.39, CALU 4.19, LRU 5.08, LFU 4.78).
CALU spending less than LU while scoring higher favours the result rather than
confounding it.

---

# Ninth pass — J credited on the residual-copy scale

At the author's direction, delivered freshness is now credited against R_D on
**both** service paths, not R_D for a cache hit and T_D for a fresh fetch.
`preface/engine.py`, three sites:

```python
state.J += waiting_c * residual(state.episode_start[c], t, cfg)   # was: * remaining
```

Rationale: `expire_cache` keeps a copy servable until `residual(born,t) <= 0`,
i.e. for R_D slots, so R_D is the horizon over which a delivered copy is
useful. Crediting a fresh fetch at T_D and the same item at R_D one slot later
valued one delivery 10x differently depending on the path. `remaining` stays
T_D-based in the forwarding *decision*, where it belongs: probing past the
content lifetime is pointless.

**Scope: caching suite only.** Every other suite sets `R_D=None`, so
`residual_cap == T_D` and the two expressions are algebraically identical.
Verified bit-identical against the released forwarding-suite baseline
(J_norm at B=5 = 14.724063 before and after, same `sliced_world`, 10 seeds).
24/24 tests pass.

SAT and HR are unchanged everywhere -- J is pure accounting and enters no
decision.

## Effect on the caching-suite conclusion

| K | LU J | CALU J | diff | sigma |
|---|---|---|---|---|
| 1 | 60.34 | 59.65 | -0.68 | -3.2 |
| 5 | 75.26 | 74.39 | -0.88 | -3.0 |
| 9 | 81.12 | 79.73 | -1.38 | -5.8 |
| 10 | 82.30 | 81.48 | -0.82 | -2.9 |

CALU still trails LU on J at every capacity, but by ~1% of the value, and the
gap clears five combined standard errors at 1 of 10 capacities while 6 of 10
fall below three. Under the old mixed scale the same deficit read 5-9 sigma.
The paper now says the SAT advantage is not bought at a freshness cost large
enough to resolve, rather than that it is bought with staleness.

Note this did **not** change the ordering: CALU leads J only when the notebook's
admission-test unit mismatch is present. Measured in the notebook under both J
conventions -- mixed: CALU +2.2 as written, LU +1.6 fixed; all-R_D: CALU +1.1
as written, LU +1.4 fixed. The admission test decides the ordering; the J scale
decides only the magnitude and significance.

---

# Tenth pass — an external forwarding baseline (NFD BestRoute/ASF)

Referee: "effectively zero comparisons against a genuinely competitive external
scheme." Correct. FRESH is our own s=0 ablation and LA prices no energy.

## Bullet 1, NFD BestRoute/ASF — implemented

`preface/engine.py::forward_step_nfd`, `PolicySpec NFD`, `cfg.RETX_INTERVAL`.
Under Assumption 2 the FIB names one producer per Interest, so interface
*ranking* -- the whole of what separates BestRoute from ASF -- is degenerate
and the two coincide. What survives is retransmission behaviour: re-express
until the Interest lifetime expires, at most once per suppression interval, no
energy price. That is **strictly stronger than LA**, which abandons after one
attempt per duty-cycle period, so folding the two together would have
understated the baseline badly (LA SAT 0.400 against BestRoute's 0.722 at its
loosest setting).

Both schemes have exactly one knob trading energy for service, so comparing at
one setting each would let the choice of setting decide the answer. R27 sweeps
both and reports the best either achieves at or below each budget:

| budget | PA SAT | NFD SAT | PA HR | NFD HR | PA J | NFD J |
|---|---|---|---|---|---|---|
| 1.5 | **0.420** | 0.357 | **0.355** | 0.268 | **10.7** | 10.3 |
| 2.0 | **0.470** | 0.357 | **0.355** | 0.268 | **13.7** | 10.3 |
| 2.5 | 0.521 | **0.600** | **0.355** | 0.285 | **16.7** | 14.2 |
| 3.5 | 0.561 | **0.653** | **0.355** | 0.294 | **18.8** | 16.3 |
| 4.5 | 0.613 | **0.683** | **0.355** | 0.307 | **21.2** | 18.5 |

PreFACE dominates on HR (16-33%) and on J -- the objective (7) maximises --
(4-36%) at **every** budget. On SAT it wins only below 2.2 probes/slot and
loses by up to 18% above it. Reported as such: SAT counts every issued request
alike, BestRoute persists on all of them including the tail, PreFACE abandons the
tail by design. New operating-region boundary; the nominal B=5 sits on the
favourable side.

## Bullets 2 and 3 — not done, and why

* **CFPC [20].** Cannot be folded into LA: it is a *retention* rule, not a
  forwarding one, so "it only decides where the data is" does not apply. A
  faithful port needs the paper's admission pseudocode, which is not in this
  tree. The existing disclosure in Sec. X-I (LU combines the same two
  quantities; not a port) remains the honest position. AUTHOR ACTION.
* **DRL caching [26]-[28].** Same objection, plus a weak re-implementation
  would be worse than none -- a strawman DRL baseline invites the reply that it
  was undertrained. Either port one properly or narrow the claim about
  exploration cost to what the learning results already measure.

## Cost

Section VII compressed, `fig:learning` removed (its numbers stay in
Section X-J). 16 pages. 24/24 tests pass; the NFD policy touches no existing
code path.

---

# Eleventh pass — the relaxation framing

Referee: "Sections IV-B, IV-C and much of the Lagrangian apparatus are
decorative: lambda functions as a tuning knob calibrated to hit an energy
target, not as a shadow price."

Substantially fair. One part is not.

## The factual error: the dual update *was* exercised

`data/2026_1forwarding_dual_convergence.csv` has existed all along (9 budgets,
30 iterations each) and its tables were inlined in `preface-data.tex`, but **no
figure plotted them** -- the traces had been relegated to a "supplementary"
that this version does not have. Our presentation failure, not the referee's
mistake to make.

Now in Section IV-C as a compact table (a table beat a figure on space and is
more convincing anyway, being exact):

| budget B | 1 | 2 | 3.5 |
|---|---|---|---|
| recovered lambda* | 2.498 | 1.846 | 1.024 |
| realised energy | 1.002 | 2.039 | 3.505 |

Converges in under 30 iterations from a common lambda_0=0.5, lands within 0.04
of all nine budgets, and lambda* falls monotonically in B -- the qualitative
signature a shadow price must have.

## The substantive part: taken, via option (b) stated precisely

Added to Section IV-B, "What this derivation does and does not establish":

* The relaxation is exact **as a relaxation**, and Prop. V.1 solves the relaxed
  per-item problem exactly. What is deployed is not that solution: (10) is a
  myopic approximation to the exact marginal of L.
* lambda* is therefore the correct multiplier **for that surrogate**, not
  dJ*/dB. Stated, not buried.
* (10) is not the Whittle index; indexability is not established; no optimality
  guarantee transfers.
* The theoretical content is the **form** of the rule -- one price in both
  layers, a threshold in belief and residual lifetime, a dual update recovering
  the price from slack -- not a bound on the gap to the constrained optimum.
* Explicit invitation: a reader taking the rule as a priced heuristic index
  with an empirical calibration loses nothing in Sections VI--X.

## The 22x, decomposed rather than conceded

Substituting the router's pending count for rho_c repairs exactly the
rate-versus-batch error and moves the ratio 22 -> 2.4. So the omitted batch
accounts for ~9x and the omitted continuation value for the remaining 2.4x. The
gap is identified, not residual. And repairing it makes the policy *worse*
(SAT 0.494 -> 0.473 over 20 populations), which is reported.

## Option (a) not attempted

Proving indexability or computing the Whittle index for small N is a genuine
piece of work, not a revision edit. An exact DP over the joint state is
O(T_D^{2N}) and intractable past N=3 even before the cache dimension; a
half-verified "exact optimum" would be worse than none. Flagged as the honest
route to a stronger theoretical claim if the authors want it.

## Cost

`tab:crossovers` removed (its values are quoted in prose), plot heights
reduced, Section II's sequential-decision paragraph and the conclusion
compressed. 16 pages.

---

# Twelfth pass — referee report (~55-60%, major revision)

## Blocking

* **B1 abstract 313 words vs TNSM 75-200.** Rewritten to **199**. Cut the
  CALU/LRU/LFU retention numbers entirely (secondary result, and the deployed
  rule is alpha=0 -- this also fixes **M5**, the abstract advertising a rule the
  paper does not deploy) and compressed the NFD comparison to one clause. Added
  one clause on what the relaxation does and does not establish, per the
  referee's closing suggestion that the IV-B answer be made prominent enough
  that it cannot read as a concession extracted late.
* **B2 Section XI-A miscount.** Ours, introduced when the NFD boundary was
  added. "Two regimes" -> "Three regimes"; "Loose budgets are the third" ->
  "the second"; "Fairness is the third" -> "the permanent cost rather than a
  regime".
* **B3 17 pages.** The referee's copy predates the previous pass. Now **16**,
  after removing the NDN-forwarding tutorial figure (see below).

## Major

* **M1 Section X-D self-contradiction.** Real. The bit-identical claim is at
  the rescaled price; the 24.4% figure is at a common lambda. Reordered so the
  common-lambda column is *introduced as such* before its result: "One column
  of that sweep must be read with care... a difference in operating point, not
  a second measurement of the reduction."
* **M2 nominal point 7.3% inside the NFD crossing.** Now volunteered with the
  arithmetic (2.04 realised against a 2.2 crossing) plus the deployment
  consequence, rather than left to be computed.
* **M3 coupling claim evaluated with the layers disconnected.** Stated plainly
  in X-A: contribution (i) rests specifically on Section X-G.
* **M4 sample sizes scattered.** Collected in one sentence in X-A: 10 seeds /
  20k slots for sweeps, 20 populations for mechanism claims, 20 seeds for
  retention, 500k slots for the learning horizon.

## Minor

* Positive part in (22) now `\big[b_c-1\big]^{+}`.
* Restless-bandit paragraph no longer ends with an invitation ("the natural
  next step" -> "would strengthen the theory; nothing below depends on it").
* Remark 2's 5-population probe: table dropped (referee's own B3 suggestion),
  numbers kept inline, and the smaller sample now disclosed as a
  direction-of-effect check whose direction runs against the concern.
* The constant 0.355 HR column explained: hit rate is non-monotone in the
  price, peaking at 0.963 probes/slot, so every larger budget has the same
  best-achievable value. Hit rate is the one metric more energy cannot buy.

## The page cost, and the one judgement call

Fitting M2-M4 and the minors needed roughly a page. Taken from: Remark 2's
table, Section II's Synthesis / popularity-freshness / AoI paragraphs, and
**`fig:ndn_forwarding`** -- the NDN packet-forwarding tutorial figure, which
was the only float in the paper carrying no measurement. The alternative was
deleting a results figure. Flagging it because that figure was specifically
requested: restoring it means dropping something else, most cheaply
`fig:producers`, whose crossings are all quoted in prose.

---

# Thirteenth pass — NDN forwarding strategies as deployed

Previously the external baseline was BestRoute with a *fixed* suppression
interval, swept as a knob. That traces the strategy's frontier but is not how
any of them is actually configured. Now implemented as deployed.

## Code

* `preface/config.py`: `RETX_BACKOFF`, `RETX_MULT`, `RETX_MAX`, `RETX_INTERVAL`.
* `preface/engine.py`: `forward_step_nfd` gains exponential backoff --- the
  suppression interval starts at `RETX_INTERVAL` and multiplies by `RETX_MULT`
  per retransmission of the same Interest, capped at `RETX_MAX`. NFD's defaults
  are 10 ms / x2 / 250 ms; one slot is one retrieval round trip (~10 ms), so
  1 / x2 / 25 slots. State: `retx_gap`, reset on success and on expiry.
* `experiments/run_r28_forwarding_strategies.py`: the comparison.

Strategy coverage, and what is honestly distinguishable here. Assumption 2
leaves one next hop per name, so interface *ranking* is degenerate and what
separates the strategies is retransmission behaviour:

| strategy | as modelled |
|---|---|
| BestRoute | backoff 1 / x2 / 25 slots (NFD defaults) |
| Multicast | no suppression, retransmit every slot |
| ASF | ranking and 5% alternative-probing both inert with one face; RTT-derived timer is one slot -> **coincides with Multicast**, reported as such rather than as a row we cannot distinguish |
| LA | one attempt per duty-cycle period (existing) |

None prices energy, so each lands wherever its retransmission policy puts it.
Comparing at those points would compare policies at different budgets, so R28
bisects lambda to each baseline's **own** realised energy first.

## Result: PreFACE leads every strategy on J and on HR, at that strategy's energy

| baseline (its own energy) | probes/slot | dSAT | dHR | dJ |
|---|---|---|---|---|
| BestRoute, NFD defaults | 4.67 | -5.1% (-30.5s) | +3.0% (+13.2s) | +12.9% (+66.6s) |
| Multicast / ASF | 5.00 | +9.8% | +132% | +281% |
| BestRoute, suppression 20 | 2.47 | -0.7% (-4.0s) | +21.8% | +15.5% |
| LA | 1.92 | +21.6% | +27.0% | +18.7% |

Consistent with the frontier result: PreFACE dominates on the objective (7)
maximises and on hit rate against every deployed strategy, and trails BestRoute
on raw satisfaction. Multicast is the instructive failure -- satisfaction
comparable to BestRoute's, hit rate 0.141 and J 5.76, because serving
everything by fresh fetch seeds almost no reuse.

24/24 tests pass; the backoff path is inert when `RETX_BACKOFF=False`, so R26
and R27 are unchanged.

## Page accounting (answering "it is creating more pages")

Measured against a **stand-in** 54-entry `ref.bib`, since the real one is not in
this tree: **body ~15 pages, bibliography ~2, total 17**. The body is what these
edits control; the bibliography depends entirely on the real file, and real IEEE
entries (full author lists, DOIs) run longer than the stand-in's three lines
each. Any page count quoted here should be read as "body + whatever your
bibliography costs".

## Plots added (Fig. 7, `fig:curves`)

`experiments/run_r29_curves.py` emits three CSVs -- PreFACE's lambda sweep,
BestRoute's suppression sweep, and the deployed strategies as isolated points --
all in the (realised energy, service) plane. Two panels, SAT and HR.

BestRoute is drawn as **points, not a curve**: its suppression interval maps
non-monotonically to realised energy, because lengthening it frees the per-slot
radio budget for other pending items, so energy and service do not fall
together. Connecting them would draw a line through a path that doubles back.

What the figure shows at a glance: on HR the two never touch, PreFACE above
BestRoute across the whole range, with Multicast far below both; on SAT they
cross at 2.2 probes/slot.

Page cost: the figure and the per-strategy table put the body at ~15 pages,
17 with the stand-in bibliography.

---

# Fourteenth pass — T_D vs R_D semantics

Question raised: the nodes duty-cycle with T_D and the data is valid for R_D, so
what is wrong with the notebook's admission test?

## The mismatch is independent of which semantics you choose

`_admit_by_utility` ranks the incoming item by `remaining = T_D - (t -
episode_start)` and every incumbent by `residual(born,t) = R_D - (t - born)`.
Under either reading those are different quantities:

* paper's reading (T_D = content lifetime = duty-cycle period): a scale
  mismatch, 20 against 200;
* the reading above (T_D = duty-cycle period only, data valid for R_D):
  `remaining` is then not a freshness at all, it is the **fetch deadline** --
  how long the router keeps probing before the producer redraws its state and
  the belief resets. Ranking a candidate by how much probing time is left,
  against incumbents ranked by how much validity is left, is a category error
  rather than merely a scale one.

Either way the retention rule should rank by value-if-kept, which is validity:
`residual(episode_start[c], t)` for the candidate too. Same one-line fix.

## What the second reading additionally implies, measured

If data is valid for R_D, then a successful fetch is worth `R_D - age`, not
`T_D - age`, so the forwarding gain should use it as well. Implemented behind
`cfg.GAIN_USES_RESIDUAL` (default False, inert wherever `R_D is None`, so the
forwarding suite is bit-identical and 24/24 tests pass). The give-up deadline
stays at T_D under both readings -- that bound is about the belief resetting
when the producer redraws, not about the data going stale.

Caching suite, C_H=6, matched at 3.93 probes/slot, 20 seeds:

| value of a success | rule | lambda | SAT | HR | J |
|---|---|---|---|---|---|
| T_D - age | LU | 0.0051 | 0.4640 | 0.1951 | 77.21 |
| T_D - age | CALU | 0.0049 | 0.4767 | 0.2051 | 76.14 |
| R_D - age | LU | 0.0928 | 0.4634 | 0.2069 | 75.66 |
| R_D - age | CALU | 0.0869 | 0.4803 | 0.2179 | 75.21 |

**The choice is nearly inert at matched energy.** SAT is unchanged to three
decimals, HR improves ~6%, J falls ~2%, and the price rises about 18-fold to
compensate. The reason is the same one behind the s=0 identity: multiplying the
gain by a near-constant factor is largely absorbable into lambda. The
CALU-over-LU ordering (ahead on SAT and HR, behind on J) survives both.

So the conclusions do not depend on this modelling choice -- but the notebook
should still pick one and apply it in all three places (forwarding gain, J
credit, admission test) rather than two of one and one of the other.

---

# Fifteenth pass — isolating what the link-aware exponent is worth

Proposed test: construct a case where popularity and residual freshness do not
discriminate, so that the only thing separating items is how hard they are to
re-fetch. Then alpha=1 should win, because that is the single quantity it
prices.

`experiments/run_r30_calu_isolated.py`. Caching suite at Zipf skew **s=0**, so
every item has the same rho_c = C*gamma/N and rho cancels from both utilities:

    U_LU(c)   = R_c              rank by residual freshness alone
    U_CALU(c) = R_c / n_{i(c)}   rank by freshness per unit of re-acquisition cost

Link quality (80x spread) is then the only discriminating signal. Matched
energy, lambda recalibrated per rule per capacity, 20 seeds.

| K | LRU | LFU | LU | CALU | CALU-LU (SAT) | sigma | dHR |
|---|---|---|---|---|---|---|---|
| 2 | 0.4421 | 0.4449 | 0.4426 | 0.4542 | +0.0116 | 11.5 | -0.0007 |
| 5 | 0.4512 | 0.4584 | 0.4509 | 0.4749 | +0.0240 | 25.2 | -0.0001 |
| 10 | 0.4757 | 0.4797 | 0.4757 | 0.5033 | +0.0276 | 24.0 | -0.0003 |

CALU leads at every capacity, by roughly **twice** the margin it achieves when
popularity also varies (+0.0257 against +0.0145 at K=6). Note LU collapses onto
LRU here (0.4509 vs 0.4512 at K=5) -- with rho constant, ranking by R_c alone is
almost ranking by recency, which is the right sanity check that the isolation
worked.

## Mechanism check

Mean n_i over the resident set at K=6: **LU 0.4648, CALU 0.1609**. CALU holds
items behind links 2.9x worse, which is exactly what 1/n_{i(c)} instructs. The
utility is doing what it claims.

And the gain is *not* extra reuse: hit rate is unchanged throughout
(|dHR| <= 0.0007, within 2 standard errors). It is avoided expense -- probes not
spent re-acquiring items that would mostly have failed become available for
items that succeed. That is the argument for alpha=1 stated in its own terms and
confirmed.

This does not contradict Proposition VI.1, which concerns an
energy-constrained forwarding layer truncating the dispersion; here the budget
is slack and the dispersion survives to the cache.

## Build note

The stand-in `ref.bib` was lost when the scratch directory was cleaned, so one
intermediate measurement reported 16 pages with **no bibliography at all** (the
.bbl had zero entries and LaTeX raised "missing \item"). Regenerated:
**17 pages, body ~16, bibliography ~1** with the stand-in.

## Fig. 6 rebuilt as 2x3, matching the notebook's two sweeps

`experiments/run_r31_link_sweep.py` adds the channel-state axis: N_LINK_HIGH
over [0.05 ... 0.8] with N_LINK_LOW fixed at 0.01 and C_H=6, which is the
notebook's `LINK_QUALITY_SWEEP` exactly. The world is rebuilt at each setting
(N_LINK is drawn there) and lambda is recalibrated per rule per point, so the
comparison stays at matched realised energy rather than at a common price that
a change in link quality would silently revalue.

Figure is now 3 columns (SAT, HR, J) x 2 rows (cache capacity, channel state),
four retention rules in each panel.

| n_max | LRU | LFU | LU | CALU |
|---|---|---|---|---|
| 0.05 | 0.0661 | 0.0661 | 0.0661 | 0.0661 |
| 0.10 | 0.0742 | 0.0742 | 0.0742 | 0.0742 |
| 0.20 | 0.1642 | 0.1624 | 0.1724 | 0.1718 |
| 0.35 | 0.2505 | 0.2673 | 0.3203 | 0.3334 |
| 0.80 | 0.3343 | 0.3756 | 0.4594 | 0.4767 |

Below n_max <= 0.1 all four rules coincide to four decimals -- too few fetches
succeed for the resident set to be contested, so retention has nothing to
decide. This is the same effect the forwarding suite shows and it is now
visible rather than asserted. They separate from 0.2 upward, with CALU ahead of
LU from 0.35 on.

## J in the isolated (s=0) regime

Asked whether CALU also leads on J there. It does, at every capacity:

| K | LRU | LFU | LU | CALU |
|---|---|---|---|---|
| 2 | 87.74 | 87.61 | 87.84 | **89.32** |
| 5 | 89.20 | 87.93 | 89.17 | **91.80** |
| 10 | 92.81 | 88.32 | 92.92 | **94.57** |

+1.5 to +2.6 over LU, 7.3-14.2 sigma. So with popularity uniform CALU is best on
SAT and on J, and hit rate is a tie -- and the tie is structural, not
coincidental: HR is 0.0206 at K=2 and 0.1009 at K=10 under *every* rule, i.e.
C_H/N to three decimals. With demand uniform any K resident items give the same
hit probability, so retention cannot act through reuse at all; the only thing
left is what a miss costs, which is exactly what 1/n prices. Stated in the paper.

Page position: 17 total, body ~16, bibliography ~1 with the stand-in.

---

# Sixteenth pass — referee item 1: the retention results were out-of-model

Correct, and it is the most serious thing anyone has found. Assumption 6 gives
every item lifetime T_D with zero value once expired; Assumption 4 has cached
copies go stale at a period boundary. The caching suite sets R_D=200 against
T_D=20, so copies stay servable ten content lifetimes past expiry. Every number
in Fig. 6, the 3.3x store claim, and the s=0 isolating experiment were obtained
in a regime the propositions forbid.

## Scope: which results are affected

Not all of them. `forwarding_suite` has `R_D=None`, so residual_cap == T_D and
it is **in-model**. The LU-vs-LRU result quoted at the head of Section X-J
(+116% / 28% / 16% on HR at K=1/5/10) comes from that suite and stands.
Everything drawn from `caching_suite` does not.

## Re-run in-model (`run_r32_inmodel_retention.py`, R_D=None, else identical)

| K | LRU | LFU | LUF | LU | CALU | CALU-LU | LU over LRU |
|---|---|---|---|---|---|---|---|
| 1 | 0.3094 | 0.3094 | 0.3231 | 0.3239 | 0.3249 | +0.0010 (0.9s) | +4.7% |
| 2 | 0.3146 | 0.3173 | 0.3294 | 0.3290 | 0.3316 | +0.0026 (2.1s) | +4.6% |
| 5 | 0.3299 | 0.3324 | 0.3345 | 0.3344 | 0.3354 | +0.0010 (0.8s) | +1.4% |
| 10 | 0.3359 | 0.3361 | 0.3360 | 0.3362 | 0.3361 | -0.0001 (0.1s) | +0.1% |

**CALU is unresolved against LU at every capacity** (0.1-2.1 sigma, against the
paper's own >5 threshold). The out-of-model advantage does not survive.

Two consequences, one of them favourable:

* The positive half of Contribution (iv) and all of Fig. 6's CALU claims must be
  withdrawn or R_D promoted to a first-class model quantity in Section III with
  the analysis re-derived.
* **Proposition VI.1 is confirmed, not contradicted.** It predicts alpha=1 is
  inert wherever the model holds; in-model it is inert. The apparent exception
  was manufactured by running outside the assumptions. The negative result is
  now supported by the in-model evidence rather than undercut by an
  out-of-model counterexample.

Also: LU's edge over LRU shrinks to +4.7% at K=1 and +0.1% by K=10 in this
suite, and **LUF -- measured popularity times residual freshness, the CFPC
family's two quantities -- ties LU everywhere** (0.3231 vs 0.3239 at K=1). That
is the nearest available external caching baseline and it says the retention
rule is not what carries the paper.

# Referee item 2: why the better coefficient serves worse, developed

Matched at 2.487 probes/slot, forwarding suite, 10 seeds:

| index | lambda | SAT | HR | weight CV | top item's share of weight |
|---|---|---|---|---|---|
| rho_c (deployed) | 1.615 | 0.5218 | 0.3452 | 0.801 | 0.436 |
| pending count | 15.236 | 0.5012 | 0.3199 | 0.311 | 0.270 |

The pending count is the better *estimator* -- it closes the envelope ratio from
22 to 2.4 -- and the worse *ranking signal*. It compresses the weight
distribution: coefficient of variation 0.801 -> 0.311, and the top pending
item's share of total weight 43.6% -> 27.0%. Concentration is the mechanism
(Section X-C), so flattening the weight costs 3.9% of SAT and 7.3% of HR.

Accuracy in level and discrimination in order are different properties of an
index, and the surrogate trades the first for the second. That is a sharper
statement than "a pending count floors every item at one waiting request" and it
is measured rather than asserted.

---

# Seventeenth pass — option 2: R_D promoted to a model quantity

## Section III

Two horizons, kept apart, with an NDN identity for the second:

* **T_D** --- the producer's duty-cycle *and* republication period. It bounds
  how long a belief about availability is meaningful, hence how long an episode
  may be pursued.
* **R_D >= T_D** --- how long a *delivered copy* stays servable. In NDN this is
  the Data packet's freshness period, set by the producer and honoured by every
  Content Store. How often a sensor publishes and how long a reading stays
  useful are different quantities.

Assumption 6 restated over both, with the explicit clause that **R_D = T_D
recovers the single-horizon model and every expression reduces to its
single-horizon form**. Assumption 5's "all cached copies become stale" at a
period boundary is withdrawn: the boundary resets the belief, not the cache.

## Re-derivation

| quantity | was | now |
|---|---|---|
| RToF (5) | T_D - (tau - t_f) | **R_D** - (tau - t_f) |
| index (10) | rho·b·n·(T_D - t) | rho·b·n·(**R_D** - t) |
| threshold (11) | lambda·e / (rho·n·(T_D-t)) | lambda·e / (rho·n·(**R_D**-t)), for t < T_D |
| J (23) | h·T_D/2 + (s-h)·T_D | h·**R_D**/2 + (s-h)·**R_D** |

The two horizons now enter in different roles and this is stated in
Proposition V.1: **R_D prices what a success delivers, T_D bounds how long it
may be pursued.** Remark 6 renamed to the R_D/2 approximation.

`preface/engine.py`: the value of a success is unconditionally
`residual(episode_start, t, cfg)`; the `GAIN_USES_RESIDUAL` flag is gone. The
give-up test stays T_D-based. Verified **bit-identical** on the forwarding suite
(J_norm at B=5 = 14.724063 before and after, same world, 10 seeds) because
R_D is None there. 24/24 tests pass.

## Caching results re-run under the re-derived threshold

All three sweeps regenerated. CALU's advantage **survives**, and is larger:

| | before (out-of-model) | after (re-derived) |
|---|---|---|
| CALU over LRU, SAT | 25.7-47.5% | 17.6-38.8% |
| CALU over LFU, SAT | 23.0-30.1% | 17.1-25.5% |
| CALU - LU, SAT | +0.004..+0.019 (3.0-9.5s) | +0.006..+0.018 (4.0-10.0s) |
| isolated (s=0), SAT | +0.012..+0.028 (11.5-25.2s) | +0.016..+0.034 (13.9-29.2s) |
| isolated, J | +1.5..+2.6 (7.3-14.2s) | +2.0..+3.1 (8.9-14.5s) |
| resident mean n_i at K=6 | 0.161 vs 0.465 | 0.102 vs 0.450 (4.4x) |
| 3.3x store equivalence | holds | holds (CALU at K=3 = 0.5112 >= LRU at K=10 = 0.4861) |

One earlier finding **does not survive and has been removed**: "below
n_max <= 0.1 all four rules coincide exactly". Under the re-derived threshold a
success is worth R_D rather than T_D, so probing continues where it previously
stopped, the cache fills even on a poor channel, and the rules separate across
the whole axis (at n_max=0.05, LU and CALU lead LRU by 17.7% and 19.6%). Caption
and text updated.

## What this settles

The retention evaluation is now inside the assumptions the propositions are
stated under, Proposition VI.1 keeps its scope (alpha inert at R_D/T_D=1, which
is the forwarding suite), and Section X-J reports the single-horizon collapse
explicitly: at R_D = T_D, CALU-LU is 0.1-2.1 sigma everywhere and LU leads LRU
by 0.1-4.7%. The exponent needs a servable horizon longer than the refresh
interval before it has anything to price -- which is now a statement in the
model rather than an accident of configuration.

## Still open from that report

Items 3 (ndnSIM cross-validation), 4 (title/abstract framing to the tight-budget
regime), 5 (registry recommendation contradicts contribution (v)), and 6 (CFPC
proper, DRL baseline) are untouched.

---

# Eighteenth pass — completing the two-horizon propagation

Referee: the refactor stopped ~60% through; Sections VI and VIII contradicted
Section III. Fair, and the mechanical pass is done. Every T_D was classified as
refresh interval or servable horizon.

## Converted to R_D (value scale)

| location | was | now |
|---|---|---|
| III-A heading | "One timescale, used twice" | "Two timescales" |
| III-A after (1) | a fetch delivers T_D | R_D |
| Remark 1 | "one timescale means T_D is both..." | restated as the one-item-per-producer caveat, min(T_P, R_D) |
| V, gain text | delivering freshness T_D-t | R_D-t |
| V, decay | (T_D-t) decays | (R_D-t) |
| V, statistic | rho·b·n·(T_D-t)/e | (R_D-t) |
| V, FRESH reduction | b >= le/(n(T_D-t)) | (R_D-t) |
| Prop VI.1, A(lambda) | ...(T_D-t) >= le | (R_D-t) |
| Prop VI.1, truncation | n >= le/(rho·d·T_D) | **le/(rho·d·R_D)** |
| IX pseudocode | order by ...(T_D-t) | (R_D-t) |
| X-D s=0 reduction | both tests in (T_D-t) | (R_D-t) |

## Kept as T_D (timing)

Episode bound `m <= T_D`, per-period energy `e/T_D`, batch `b_c = rho_c T_D/m_c`,
belief period, nominal parameters.

## The three substantive items

1. **(14)'s horizon fixed.** `R_c = tau_end - tau` is replaced by a numbered
   equation `R_c(tau) = [R_D - (tau - t_f)]^+`, stated to be what the simulator
   evicts on and what (5) credits, reducing to the old form at R_D = T_D. The
   paper now describes the code.
2. **Proposition VI.1 now predicts the boundary.** With the truncation point at
   `le/(rho·d·R_D)`, larger R_D lowers it, so surviving dispersion *increases*
   in R_D/T_D. Added as an explicit prediction, with the sweep verifying it --
   theory-predicts-experiment rather than coexistence.
3. **Section VIII scope stated at its head**: closed forms derived for R_D = T_D,
   validated there; at R_D > T_D a copy spans R_D/T_D renewal cycles so (19)
   under-counts hits by construction, and Fig. 6 is measured rather than
   modelled. Remark 10's "periods self-contained" clause rewritten to say
   R_D = T_D outright.

## Prop V.1: "doubly decreasing" conceded

At R_D/T_D = 10 the (R_D - t) factor falls ~10% across an episode, so stopping
is belief-driven and the bound at t = T_D is a hard truncation, not an economic
one. Monotone belief suffices, so the proposition stands; the sentence is in.

## The R_D/T_D sweep -- 9 points, not 2

Re-run under the re-derived threshold, C_H=6, matched at 6.05 probes/slot:

| R_D/T_D | 1 | 2 | 3 | 4 | 5 | 8 | 10 | 15 | 20 |
|---|---|---|---|---|---|---|---|---|---|
| dSAT | -0.0003 | +0.0065 | +0.0103 | +0.0085 | +0.0108 | +0.0157 | +0.0156 | +0.0183 | +0.0169 |
| sigma | 0.2 | 4.5 | 6.5 | 4.9 | 6.1 | 7.7 | 6.5 | 8.5 | 8.2 |

Zero at ratio 1 (0.2 sigma) as the proposition requires; weakly resolved by 2,
resolved from 3. **It is not monotone** -- it dips at 4 and 10 -- so the text
reports the boundary rather than a shape, and the earlier monotonicity claim
made from two points is withdrawn. `R_D >~ 3 T_D` now replaces "substantially
exceeds" in all three places (contribution (iv), X-J, XI-B). J moves the other
way and grows with the ratio, +0.04 at 2 to -3.80 at 20.

## Two errors the referee caught

* K/N arithmetic: **N = 100** in the caching suite, so K/N = 0.020 at K=2 and
  0.101 at K=10. Sentence rewritten and N stated.
* sigma convention: the caching CALU--LU margin is now "weakly resolved at the
  smallest capacities (4.0), resolved from C_H=3 (6.9-10.0)".

18 pages with the stand-in bibliography; the sweep table and the Prop VI.1
paragraph cost about a page.

## Still untouched

CFPC/PF-EdgeCache baseline, ndnSIM cross-validation, the X-K/XI-B contradiction
over the popularity registry, dJ*/dB operational definition, Remark 2's 5
populations, the X-D revision artefact, the inline pseudo-tables.

---

# Nineteenth pass — CFPC ported and added as a baseline

The CFPC paper (Amadeo, Ruggeri, Campolo, Molinaro, Mangiullo, "Caching Popular
and Fresh IoT Contents at the Edge via NDN") was supplied, so the rule is now a
**port, not a reconstruction**. `preface/engine.py::cfpc_tick` and the `"cfpc"`
branch of `_admit_to_cache` implement its Section III:

* interval T = min_c FP(c), the shortest freshness period (homogeneous here, so
  T = residual_cap);
* per-content popularity EWMA (2) and thresholds Theta_P (3)-(4), Theta_F (5),
  alpha = 0.125 as the paper fixes;
* admission: unsaturated store caches unconditionally; otherwise unpopular
  packets (P < Theta_P) are dropped, popular long-lived ones (FP >= Theta_F)
  cached, popular short-lived ones cached with probability FP/Theta_F (6);
* LRU replacement, as that paper's evaluation uses throughout.

One deliberate deviation, documented in the code: eqs (1)-(4) sample popularity
as the share I_c/I_tot but threshold it against the mean *count* I_tot/M, which
are not commensurable. We use count against mean count -- equivalently share
against 1/M -- which is the test (3)-(4) describe.

## Result: CFPC is much the closest baseline

| K | LRU | LFU | **CFPC** | LU | CALU | CALU over CFPC |
|---|---|---|---|---|---|---|
| 1 | 0.3632 | 0.3632 | 0.3760 | 0.4216 | 0.4272 | +13.6% (39.6s) |
| 5 | 0.3992 | 0.4470 | 0.5156 | 0.5437 | 0.5541 | +7.5% (17.9s) |
| 10 | 0.4861 | 0.5254 | 0.5994 | 0.6027 | 0.6152 | +2.6% (7.4s) |

CALU leads CFPC by **2.6-17.1%**, against 17.6-38.8% over LRU and 17.1-25.5%
over LFU, and **the margin narrows monotonically with capacity**: at C_H=10, LU
and CFPC are within **0.2%** of each other. The separation is information, not
structure -- CFPC estimates popularity from its own request stream while (14) is
given rho_c -- so the gap is what the estimator costs. This is the honest
statement of the caching contribution against the state of the art, and it is
much smaller than against the conventional rules.

## Scope owed to CFPC

Instrumented at C_H=6: of 5,519 admission attempts with a saturated store, the
popularity gate rejected **75.5%** and the freshness gate **0%**. The freshness
half of CFPC is inert here because Assumption 6 gives every content the same
freshness period, so FP(c) = Theta_F always and the long-lived branch always
fires. Stated in the text. A catalogue with heterogeneous freshness periods
would exercise it; that is a natural extension now that R_D is first-class, and
is the fair test of CFPC's full mechanism.

PF-EdgeCache is *not* implemented and the text says why: it is a placement
scheme choosing which node in a topology caches what, and this model is a single
edge router, so placement is degenerate.

The Section II disclaimer ("we do not claim it reproduces CFPC's admission
test") is withdrawn -- it does now.

24/24 tests pass. 18 pages with the stand-in bibliography.

---

# Twentieth pass — cosmetic pass against the compiled PDF

Reviewed the author's build (TGCN_25_PreFACE.pdf, 18 pp). Four rendering
defects, three of them text collisions that would have reached a reviewer.

1. **R_D/T_D table overflowed its column and printed on top of the facing
   column** (p. 15, 46.9pt overfull). Its 8 columns did not fit a two-column
   layout: the `20`, `+0.017`, `8.2` entries and the table rules struck through
   "threshold decides which producers are sampled..." in the right column.
   Transposed to 4 rows x 6 columns (two ratio blocks side by side), which is
   width-stable regardless of how many ratios are listed.
2. **Equations (21)-(23) collided with the facing column.** The `alignat`
   units annotations `[dimensionless]`, `[slots/request]`, `[energy/slot]`
   pushed past the column edge onto "item r...", "ingren...". The annotations
   were redundant --- the preceding sentence already gives all three units ---
   so the display is now a plain `align` and the sentence states them
   explicitly.
3. **Equation (16) ran into the right column**, its closing
   `N(0, n_i(1-n_i))` overprinting the word "failure". Split across two lines
   in an `aligned`.
4. **Equation (9)** was 10.9pt overfull; tightened with `\textstyle` on the
   step-size sums.
5. Strategy table (p. 13) was 4.2pt overfull; `\tabcolsep` reduced and the
   header shortened.

Remaining: one 4.3pt overfull, below the threshold at which anything visibly
crosses the margin.

## Fig. 2 caption did not describe Fig. 2

The caption was written before the artwork existed and claimed a **Top:
standard / Bottom: proposed** split. The actual figure is laid out as
**upstream Interest path / downstream Data path**, with the old-versus-new
contrast carried by two stacked FIB boxes (plain FIB above,
"Learning/planning based FIB" below, annotated with link, validity and energy
icons). Caption rewritten to describe what is drawn: the two boxes are the
substitution, the annotations are the terms of (10), and the same multiplier
prices the Content Store on the downstream path.

This is worth recording as a process point: a caption written against an
absent figure asserted a structure the figure does not have, and only reading
the compiled PDF caught it.

---

# Twenty-first pass — proofs moved into the paper as appendices

The draft promised supplementary material in five places and **no such file
existed**. Three of the five were proofs of numbered results, which would have
been found missing on first review.

Resolved by moving the proofs into the paper itself. `\appendices` before the
bibliography, three sections auto-lettered by IEEEtran:

| appendix | result | source |
|---|---|---|
| A | Proposition V.1, threshold stopping rule (incl. Lemma A.1, belief monotonicity) | `PreFACE_long.tex` `app:threshold` |
| B | Lemma V.2, realized fetch statistics | `PreFACE_long.tex` `app:realised` |
| C | Proposition VIII.1, per-item service and hit rate | `PreFACE_long.tex` `app:hitrate` |

955 words, extracted from the long version and reconciled with the current
manuscript on three axes:

1. **Spelling** -- the long version was never converted, so realis->realiz etc.
   were applied (this also renamed `app:realised` to `app:realized`,
   consistently with `lem:realized` in the main text).
2. **Two horizons** -- every `T_D` in the extracted proofs was classified. In
   Appendix A the two occurrences inside the marginal gain are the *value*
   term and became `R_D` (`\Delta = \rho_c b n_i (R_D-t) - \lambda e_p`, and
   `R_D-(t+1) < R_D-t`); the terminal condition, the horizon bound `t \le T_D`
   and the reward bound `\rho_c T_D` are *timing* and stayed. Appendix C's six
   are all renewal-cycle timing and stayed, except a parenthetical asserting
   the old single-horizon assumption, which now cites the `R_D = T_D` scope
   stated at the head of Section VIII.
3. **Stray conditionals** -- the extraction pulled an `\ifsupp` and an `\else`
   out of the long version's toggle, which broke the build ("Undefined control
   sequence", "Extra \else"). Removed.

All five supplementary promises are gone: three now point at Appendices A-C,
the Section V footnote says the estimator derivations and diagnostics are
omitted for length, and Section XI-B's "Details are supplementary" is deleted.
`grep supplementary` returns nothing.

**Cost: 19 pages, up from 18.** The appendices add roughly a page.

## Appendices compressed

949 -> 411 words. Every equation, lemma and citation kept; the prose that
restated them in words removed. Specifically dropped: the paragraph explaining
why OSLA optimality is not immediate, the walk-through of the belief-update
algebra, the paragraph arguing that the M_c trials belong to the period rather
than the episode (now one clause), and the discursive framing of the two
approximations in Appendix C (now one sentence). All three appendices fit on
page 17; page 19 carries 9% ink.

## Prose pass: reducing the machine-written signature

The paper's strongest stylistic tell was punctuation density, not word
choice. The usual LLM connectives ("Moreover", "Furthermore", "Notably",
"It is worth noting") were already absent from earlier passes, but the
draft carried 95 em-dashes, 181 semicolons and 84 italic-for-emphasis
spans across 19 pages -- roughly 20 marks of subordinating punctuation
per page, with almost every claim packed into a single long sentence
carrying two or three subordinate clauses.

Counts before -> after:

    em-dashes            95 -> 0
    semicolons          181 -> 91
    \emph{}              84 -> 7   (6 are "et al.", 1 genuine emphasis)
    "rather than"        47 -> 15
    LaTeX comment lines 118 -> 57

Constructions removed:

  - Rhetorical bold run-ins ("What existing work optimizes, and the
    observation.", "What this derivation does and does not establish.",
    "Time is independent of N; memory is not.", "Against CFPC the margin
    is small.") replaced by noun-phrase labels, which is what the venue
    actually uses.
  - Italics for stress (\emph{not}, \emph{does}, \emph{worse},
    \emph{undiluted}, \emph{every}). Journals reserve italics for terms
    at first use, not for emphasis.
  - The "not X but Y" reframe and the "X rather than Y" closer, both of
    which appeared several times per page.
  - The "Two X ..." enumeration frame, which opened 12 paragraphs;
    varied down to 6.
  - Personification ("our prior model paid for it", "the rule buys",
    "demand weighting merely suppresses").

The heavy edit was breaking multi-clause sentences into two or three.
Sentence length now varies where it previously did not.

No claim, number, citation or cross-reference changed. Build: 19 pages,
0 undefined references, 0 overfull boxes above 5pt.
