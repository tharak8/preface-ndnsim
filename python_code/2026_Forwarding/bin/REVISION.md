# Revision pass against the 23-item review list

Data for the paper now comes from **`results_v3/forwarding/`** (`\fwd` in
`PreFACE_long.tex` points there). It is `results_learning_v2/` copied verbatim, with
the analytical columns recomputed and eight new files added. Nothing in
`results_learning_v2/` or `results/` was modified.

## New experiment scripts

| Script | Review item | Output |
|---|---|---|
| `run_r1_multiworld.py` | 6 | `2026_1forwarding_multiworld.csv` |
| `run_r2_longhorizon.py` | 10 | `2026_1learning_{SAT,HR,J}_vs_oracle_long.csv` |
| `run_r3_envelope.py` | 11, 12, 13 | `2026_1forwarding_lambda_vs_budget_fine.csv` |
| `run_r4_fairness_floor.py` | 17 | `2026_1forwarding_fairness_floor.csv` |
| `run_r5_retention.py` | 7, 9 | `2026_1forwarding_retention_{cache,link}.csv` |
| `run_r6_analytical.py` | 8 | rebuilds every sweep CSV's analytical columns |
| `run_r7_cache_ordering.py` | (own finding) | `2026_1forwarding_cache_ordering.csv` |
| `run_r8_dispersion.py` | 7 | `2026_1forwarding_retention_dispersion.csv` |

Reproduce with `PREFACE_OUTPUT_ROOT=results_v3 python3.11 -m experiments.run_rN_*`.
`PREFACE_WORKERS` sets the process-pool size (default 6).

## Engine changes

* `SimConfig.RETENTION` — `"lru"` (default, unchanged behaviour, bit-for-bit)
  or `"lu"` / `"calu"` / `"lfu"`. Needed because **the forwarding simulator
  never implemented Eq. 11**: `PreFACE_forwarding.ipynb` cell 10 says so in a
  comment ("swapped for a plain recency-based baseline") and the port inherited
  it. Every number in `results/` and `results_learning_v2/` was produced under
  LRU while Algorithm 1 prints the utility rule.
* `SimConfig.RHO_FLOOR` documented; the floored-weight variant is applied by
  constructing the policy's `World.RHO`, leaving demand generation untouched.
* `_admit_to_cache` returns early at `C_H <= 0` so the cache can be disabled.
* `analytical.analytical_prediction_period` — the re-derived model (item 8).
  `analytical_prediction_corrected` is retained for comparison.

All 24 tests still pass.

## What the re-runs changed in the paper

1. **Error bars over producer populations** (item 6). Between-world SEM on
   levels is ~7x the between-seed SEM; the *paired* PreFACE−FRESH difference is
   14.9 sigma at the nominal point, not 60.8. The headline advantage drops from
   22.5% to **15.8%** on SAT and 32.9% to **23.4%** on HR. Two crossings lose
   resolution over populations (HR vs gamma; SAT at N=80) and the fixed-ratio
   SAT crossing moves earlier, to <= 80. New Section IX-C, new column in the
   crossover table.
2. **Analytical model re-derived** (item 8) with the duty-cycle period as the
   renewal cycle. MARE over the same 120 points: **39.2% -> 16.4%**; SAT
   33.4% -> 8.1%. The monotone growth of SAT error with cache capacity is gone
   (0.141->0.262 becomes 0.007-0.040, non-monotone). Lemma 1, Proposition 3,
   Eqs. (12)-(13) and (21)-(24) and both appendix proofs rewritten.
3. **The single-slot hit-rate reversal is withdrawn** (own finding, R7). It was
   a calibration artefact: the cache sweep holds lambda at the K=10
   calibration, so at K=1 both policies spend >4 probes/slot at unequal levels,
   and HR is non-monotone in energy there. At matched energy per capacity
   PreFACE leads at every K under both retention rules. The abstract,
   contribution 1, the limits section, the crossover table and the conclusion
   were corrected. The coupling claim survives in the form "the advantage is
   9.7% at K=1 and 35.6% at K=10 under the paper's own retention rule".
4. **Envelope identity** (items 11-13). The normalisation was wrong by
   C*gamma=10; with it corrected the gap is *larger*, ratio ~22. Lifting the
   per-slot probe cap does not close it (~23), so item 12's duality-gap
   hypothesis is not the cause. Disabling the cache drops it to 8.2, and the
   demand-weighted batch/rate ratio is 5.5, which together account for it: the
   index is the KKT condition of a *myopic* relaxation. Section V's "this is
   the KKT condition" claim is now qualified accordingly.
5. **Retention at Table II parameters** (item 7). LU beats LRU by 116% (K=1) to
   16% (K=10) on hit rate at matched energy, so the forwarding results are
   conservative in level. CALU ~ LU everywhere, and widening the link
   dispersion to 33x does not change that: forwarding declines to probe the
   worst links, so the cache never sees them. Recommend alpha=0 wherever
   forwarding is energy-constrained.
6. **Long horizon** (item 10). At 500k slots the learner closes 26% of the
   oracle-over-FRESH gap (was 15%); the HR lead becomes resolved (4.0 sigma),
   the SAT lead does not (2.0), J still does not cross. It also drifts 20% over
   its calibrated energy, which is reported.
7. **Fairness as a knob** (item 17). Flooring the demand weight at 1.5x mean
   matches FRESH's Jain index exactly (0.700) while keeping 14.7% more SAT.
   New subsection and Pareto figure; the fairness item left Future Work.

## Not done

* **Item 3** (verify the delta list against MSWiM'23): the conference paper is
  not in this tree. Marked `AUTHOR ACTION` in `PreFACE_long.tex`.
* **Item 4** (page limit): implemented as a `\ifsupp` toggle and measured —
  25 pages with the learning section, 23 without, ~21 without the proofs too,
  against a 14-page allowance. Moving Section IX-M is not close to sufficient;
  candidate cuts are listed in the source comment next to the toggle.
* **Item 9** (CFPC baseline): LU is argued to be the alpha=0 rule that CFPC and
  its successors implement, and is evaluated against LRU/LFU, but no literal
  port of CFPC's admission test was written. Marked `AUTHOR ACTION`.
* **Item 5**: the simulator is described and an artefact release is promised in
  the text; the DOI placeholder is marked `AUTHOR ACTION`.
