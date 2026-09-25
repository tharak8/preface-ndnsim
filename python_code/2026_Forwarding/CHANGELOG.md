# PreFACE — change log

Manuscript: `PreFACE.tex` (full, 24 pp) and `PreFACE-short.tex` (TGCN-length, 12 pp).
Repository: `github.com/tharak8/preface-ndnsim`, branch `main`.
Overleaf project: **TGCN_26_PreFACE** (`66852c27c4b9603d0921c440`).

---

## Working protocol (read this first)

**The supervisor edits `PreFACE.tex` directly in Overleaf.** The repository copy and the
Overleaf copy can therefore diverge at any time, and a push in either direction overwrites
the other. Before any edit to `PreFACE.tex`:

1. **Pull first.** Read the Overleaf copy and diff it against the local file.
2. **Adopt, do not overwrite.** Fold supervisor edits into the local copy, then push.
3. **Verify.** After pushing, read the document back and confirm it is byte-identical.

This has already mattered once: on 2026-09-23 the abstract had been rewritten in Overleaf
and `ulem` added, while the local copy still held the previous abstract. The edits were
adopted rather than overwritten (see 2026-09-24 below).

`PreFACE-short.tex` is currently maintained locally and mirrored to Overleaf. If the
supervisor begins editing it there too, the same protocol applies.

---

## Unreleased (uncommitted working tree)

Files changed: `PreFACE.tex`, `PreFACE-short.tex` (new), `PreFACE-short.pdf` (new), `PreFACE.pdf`.

### 2026-09-24 — abstract correction and comment cleanup

* Adopted the supervisor's Overleaf rewrite of the abstract into both manuscripts, with four
  corrections:
  * the phrase flagged *"[Following phrase is not clear]"* rewritten as its own sentence:
    *"A link-aware variant of this policy additionally accounts for the energy required to
    re-fetch an evicted copy over a lossy link."*
  * `\sout{than CFPC}` resolved — the struck acronym replaced by *"than the closest
    transient-content caching scheme"*.
  * *"the underlying dual function is a partially-observable problem which is shown to
    exhibit a simple optimal threshold-based probing rule"* → *"the resulting per-item
    problem is one of optimal stopping under partial observability, and it admits a simple
    threshold-based probing rule."* Fixes the repeated *shown*, and the category slip.
    **Open question for the supervisor:** the original wording called the deployed rule
    *optimal*; Section IV of both papers claims a priced threshold rule and explicitly not
    optimality for the relaxed problem. The body would need changing if the stronger claim
    is intended.
  * grammar: *"over a lossy wireless channel"*, *"under an average energy constraint"*,
    duplicated *"To this end"* removed.
* Removed the review markup: red query, `\sout`, blue `\textcolor` wrapper, `ulem` package.
* Condensed verbose LaTeX comments to one-line phrases (13 blocks short / 14 long, ~35 lines
  each). Commented-out manuscript text (the `trimmable` blocks) was **not** deleted.

### 2026-09-23 — `PreFACE-short.tex` created (12 pp)

* New TGCN-length manuscript, same preamble, same generated macros, same 57 references.
* **Sections 12 → 7**: I Introduction · II Related Work · III System Model and Problem
  Formulation · IV The PreFACE Framework · V Analytical Characterization ·
  VI Performance Evaluation · VII Conclusion.
* **Evaluation reordered** to setup → forwarding → caching → learning → operating region.
* **Floats 15 → 11.** Dropped `tab:battery`, `fig:energy`, `fig:cache`, `fig:producers`
  (Table VI carries all five axes). The 4×3 retention figure reduced to 2×3: panels 1–6
  (popularity present) kept, panels 7–12 (the *s*=0 isolation) dropped.
* **Assumptions 6 → 3** (`as:access` folded into `as:reach`; `as:within` into `as:link`;
  `as:transient` into the two-horizons paragraph). Propositions 5 → 5, Lemma 1 → 1 — all kept.
  Remarks 7 → 4 (dropped `rem:myopic`, `rem:halflife`, `rem:identify`).
* **Removed entirely:** the misspecified-models study (wake schedule, correlated link) and
  its two tables; the battery-life derivation; the delay distribution; the
  alternative-normalization check; the coverage-weight sweep table.
* **Prose rewritten** toward the supervisor's register (FRESH, MSWiM'23): mean sentence
  27.5 → 22.9 words, sentences over 55 words 6 → 0, em-dashes 18 → 0, his passive frames
  0 → 5 (*is modelled as*, *namely … is proposed*, *is implemented … and validated against
  … using extensive packet-level simulations*).
* Body words 17,238 → 7,079. 128 of the 299 generated macros used; the rest belong to
  removed material. No number retyped — every value still resolves from `results/preface-*.tex`.

### 2026-09-22 — introduction expanded (`PreFACE.tex`)

* Section I 1,123 → 1,337 words. Added, in order: the budget as an **average** constraint and
  the radio-state cost of a probe; the **two horizons**; the **belief** made explicit; demand
  concentration and the Content Store as the second decision point; what the **relaxation**
  buys; and the **fairness cost** stated up front.

### 2026-09-21 — evaluation compaction (`PreFACE.tex`)

* Section X 7,287 → 6,942 words; Table IV (sampling protocol) folded into two sentences and
  removed; Figs. 8 and 9 merged into one 12-panel figure; Figs. 4–6 given individual
  citations (Fig. 5 had been uncited); "Contribution (i)" on the capacity axis corrected to
  "(iii)". Page count unchanged at 24.

---

## Released (on `main`)

| Commit | Date | Summary |
|---|---|---|
| `5537044` | 2026-09-18 | Merge PR #1 `rename-to-preface` into `main` |
| `3897113` | 2026-09-18 | Rename remaining PACER/MACLaRN references to PreFACE |
| `4462626` | 2026-09-18 | Rewrite related work, hide trimmable text, shorten (27 → 24 pp) |
| `a27bec2` | 2026-09-17 | Answer the red review notes; add the retention axis to Table I; correct the pricing claim |
| `e08824d` | 2026-09-11 | Regenerate the NFD comparison table from current data |
| `9386e4d` | 2026-09-11 | Rename PACER → PreFACE everywhere |
| `05f37c8` | 2026-09-11 | Sixth TGCN review; supplement folded back in; manuscript renamed `PreFACE.tex` |
| `6d58c50` | 2026-09-03 | Replace derived currents with measured ones |

### Notable corrections in those commits

* **Pricing claim (a27bec2).** The paper said one multiplier priced both forwarding and
  caching. It does not: λ prices probe energy only, the retention rule carries no λ, and the
  layers are coupled through the shared budget. Corrected in the abstract, contributions,
  §IV-B, Fig. 2, Table I and the conclusion.
* **Prior conference paper (a27bec2).** The differences paragraph was moved out of the body
  into `CoverLetter.tex`; a footnote at the first FRESH citation remains.
* **Table I (a27bec2).** Gained a *cache replacement* axis; CFPC/CAL and IoTCache/PFC split
  into separate rows.

---

## Things deliberately left as they are

* **`/pacer` wire prefix** in the two ndnSIM scenarios, and the `"pacer"` arm label in
  recorded campaign CSVs (`harness.py` maps it via `LEGACY_ARM`). Renaming the prefix adds
  two bytes per packet and changes results — the contention run's SAT moved 0.053 → 0.022.
* **`data/PROVENANCE.json`** records the binary name as it actually was when the data was produced.
* **Commented-out `trimmable` blocks** in `PreFACE.tex` — hidden from the PDF, kept in source.
* **Title** still reads "Price-Driven Forwarding **and Caching**", although only forwarding is
  priced. Open.

## Open items

1. **TGCN page policy unverified** — whether 14 pages is a hard cap or the over-length
   threshold. Both ComSoc pages checked returned nothing usable. This decides whether the
   short version is required.
2. **Repository is private** but cited in §VI and the cover letter; needs to be public or
   shared with reviewers. Zenodo DOI still to be minted.
3. **§II of `PreFACE.tex`** still calls the retention rule "deliberately conventional",
   which contradicts the abstract's novelty claim. Fixed in the short version only.
4. **`pacer-shared.tex`** still sits in the Overleaf project, unreferenced — an old name
   surviving the rename. Deleting it needs one click in the Overleaf file pane.
