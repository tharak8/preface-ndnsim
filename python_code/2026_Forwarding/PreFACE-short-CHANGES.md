# `PreFACE-short.tex` — derivation from `PreFACE.tex`

Verification log: what was merged, dropped, reordered and rewritten to take the full
manuscript (24 pp) to the TGCN-length version (12 pp). Nothing here is pushed to Overleaf.

| | `PreFACE.tex` | `PreFACE-short.tex` |
|---|---|---|
| Pages | 24 | 12 |
| Body words | 17,238 | 7,079 (−59%) |
| Source lines | 3,371 | 1,478 |
| Sections | 12 | 7 |
| Subsections | 24 (incl. 3 proofs) | 14 (incl. 3 proofs) |
| Floats | 15 | 11 |
| Equations labelled | 28 | 20 |
| Generated macros used | 299 | 128 |
| References | 57 | 57 (unchanged) |

Preamble, title, author block, keywords and **Section I are byte-identical** to `PreFACE.tex`
— they were copied, not retyped. Every surviving number still expands from
`results/preface-*.tex`; no value was transcribed by hand.

---

## 1. Section mapping

| Short | Title | Built from |
|---|---|---|
| I | Introduction | §I verbatim |
| II | Related Work | §II, 839 → ~620 words |
| III | System Model and Problem Formulation | §III + §IV |
| IV | The PreFACE Framework | §V + §VI + §VII + §IX |
| V | Analytical Characterization | §VIII |
| VI | Performance Evaluation | §X + §XI |
| VII | Conclusion | §XII |
| App. | Three proofs | unchanged |

### Subsections removed as separate units

`Entities, Timing, and Freshness` · `Known Reachability, Uncertain Availability` ·
`Demand: Bernoulli Arrivals with Zipf Popularity` · `Concurrent Operation and PIT
Aggregation` · `Cache and Energy Budget` · `Objective` · `Lagrangian Relaxation` ·
`Dual Update` · `A Parameterized Retention Rule` · `Sampling Over Producer Populations` ·
`The Mechanism, Directly Observed` · `Five Axes at One Protocol` · `Against a Standard NDN
Strategy` · `Retention Policies` · `Accuracy of the Analytical Model` · `Two Misspecified
Models` · `Where the Policy Is Outperformed` · `Configuring a Deployment`

Most were merged into a parent, not deleted. The genuinely deleted content is listed in §4.

### Evaluation reordered (as requested)

`PreFACE.tex`: metrics → populations → mechanism → five axes → NFD → retention → learning →
model accuracy → misspecification → limits → guidance.

`PreFACE-short.tex`: **Metrics and Setup → Forwarding → Caching → Learning the Parameters
Online → Operating Region.** The mechanism figure, the population study, the five axes and
the NFD frontier now all sit inside **Forwarding**; retention sits inside **Caching**.

---

## 2. Formal content

| | Long | Short | Dropped |
|---|---|---|---|
| Assumptions | 6 | 3 | `as:access` → merged into `as:reach`; `as:within` → merged into `as:link`; `as:transient` → merged into the two-horizons paragraph |
| Propositions | 5 | 5 | none |
| Lemmas | 1 | 1 | none |
| Remarks | 7 | 4 | `rem:myopic`, `rem:halflife`, `rem:identify` |

Kept in full: `prop:threshold`, `prop:degenerate`, `prop:truncation`, `prop:certeq`,
`prop:hitrate`, `lem:realized`, `rem:timescales`, `rem:energyscope`, `rem:reductions`,
`rem:learnfeedback`.

### Equations dropped (8)

`eq:zipf`, `eq:rho` (demand definitions — now stated in prose), `eq:Rc` (residual lifetime —
inlined), `eq:reacquire` (re-acquisition cost — inlined into `as:link`), `eq:eabs` (joule
anchoring), `eq:nhat`, `eq:dhat` (estimator forms — now described in prose),
`eq:normalization` ( *J* = SAT · RToF — stated inline).

---

## 3. Floats

**Kept (11):** `fig:system_model`, `fig:ndn_compare`, `fig:mcrank`, `fig:curves`,
`fig:retention`, `tab:related`, `tab:notation`, `tab:headline`, `tab:worlds`, `tab:sweeps`,
`tab:learning`.

**Dropped (4):**

* `tab:battery` — battery life per slot choice.
* `fig:energy`, `fig:cache`, `fig:producers` — the three axis figures. Table VI (`tab:sweeps`)
  already carries the magnitudes for all five axes.

**Reduced (1):** `fig:retention` from 4×3 to 2×3. Panels 1–6 kept (SAT/HR/J against cache
capacity, then against channel state, popularity present). Panels 7–12 dropped (the same six
at Zipf skew *s* = 0, the isolation diagnostic). One caption, one shared legend.

---

## 4. Results removed entirely

* **Two Misspecified Models** (§X-I) — the wake-schedule study (Bernoulli / deterministic /
  jittered) and the correlated-link study (Gilbert chain, ζ = 0, 0.5, 0.8), with both result
  tables. *This is the largest evidence loss.*
* **Battery-life derivation** — per-state currents, airtime, slot-duration constraint, and the
  mA/days conversion table.
* **Delay distribution** — per-fetch vs per-served delay, medians and 99th percentiles, and the
  BestRoute delay comparison.
* **Alternative-normalization check** — *J* per served request and per joule over the 56 swept
  points (48 / 44 / 27).
* **Coverage-weight sweep** — the five-point *w* table and the non-monotone-frontier discussion.
* **Model-accuracy subsection** — the 16.4% mean absolute relative error over 126 points.
* **Dual-update exercise** — recovered λ* against budget.

### Macro families now unused (171 of 299)

| Family | Count | What it measured |
|---|---|---|
| `Nlearn…` | 26 | online-estimation detail beyond Table VII |
| `Neng…` | 24 | joule anchoring and battery life |
| `Nburst…` | 20 | correlated-link study |
| `Ncurve…` | 18 | NFD frontier detail |
| `Nwake…` | 17 | wake-schedule study |
| `Npop…` | 17 | per-axis population denominators |
| `Ndel…` | 15 | delay distribution |
| `Ncache…` | 10 | capacity-axis arithmetic |
| others | 24 | skew, catalogue, NFD table rows, isolated-figure data |

A macro being unused means the *claim* it carried was removed — useful for checking nothing
was dropped silently.

---

## 5. Prose rewritten to the supervisor's register

Measured on prose only, floats excluded:

| | Before | After |
|---|---|---|
| Mean sentence length | 27.5 words | 22.9 |
| Sentences > 40 words | 39 | 27 |
| Sentences > 55 words | 6 | 0 |
| Em-dashes | 18 | 0 |
| First person "We …" | 8 | 5 |
| Passive frames (*is proposed / modelled / validated*) | 0 | 5 |

Nineteen passages rewritten. Representative change:

> **Before** — "The construction — a per-item index, a Lagrangian relaxation and dual descent
> on the multiplier — is the standard restless-bandit recipe, intractable in general and
> resting on indexability; we verify indexability numerically at the evaluated parameters and
> do not prove it."
>
> **After** — "The construction is the standard restless-bandit recipe: a per-item index, a
> Lagrangian relaxation, and dual descent on the multiplier. Its exact solution is intractable
> in general, and its index policies rest on indexability. Indexability is verified
> numerically at the evaluated parameters. It is not proved."

Frames placed at load-bearing points: *"The retrieval problem **is modelled as** …"* (§III);
*"a novel … framework, **namely PreFACE, is proposed**"* (§IV); *"PreFACE **is implemented**
in ndnSIM … and **is validated against** state-of-the-art … **using extensive packet-level
simulations**"* (§VI).

---

## 6. Corrections present only in the short version

* §II no longer calls the retention rule "deliberately conventional" — that wording
  contradicts the abstract's novelty claim and **still stands in `PreFACE.tex`**.
* Cross-references repointed after the merge: `sec:res-nfd` → `sec:res-forwarding`,
  `sec:operating` → `sec:limits`; the roadmap paragraph rewritten for seven sections.
* References to labels that no longer exist removed cleanly (`rem:myopic`, `as:within`,
  `eq:eabs`) — 0 undefined references in the build.

## 7. Build state

Both compile clean: `PreFACE-short.pdf` 12 pp, `PreFACE.pdf` 24 pp; 0 errors, 0 undefined
references, 0 undefined citations, 0 overfull boxes, staleness guard passing.

## 8. Judgement calls worth a second opinion

1. **Dropping the misspecified-models study.** It was the densest evidence in the paper. At
   12 of 14 pages there is room to restore it (~1.3 pp).
2. **Dropping the three axis figures.** Table VI carries the numbers, but a reader who prefers
   curves loses them.
3. **Halving the retention figure.** The *s* = 0 isolation was the cleanest demonstration that
   the link-aware exponent does what it claims.
4. **Merging six assumptions into three.** The statements are preserved, but a reviewer
   tracking Assumption 4 in the long version will not find it under that number here.
