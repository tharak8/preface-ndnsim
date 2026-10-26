# results/ — every number in `PreFACE.tex`

This directory is self-contained. It holds the nine macro files the manuscript
`\input`s, the raw campaign data those numbers were computed from, and the
generators that turn one into the other. Nothing in `PreFACE.tex` depends on
a file outside `python_code/2026_Forwarding/`.

**Nothing here is hand-written.** Every `.tex` file below is emitted by a script
and carries a "do not hand-edit" header. To change a number, change the data or
the generator and rerun it.

## Why this directory exists in this form

A stale copy of `preface-learned.tex` reached two review rounds. A **missing**
`\input` file stops the build loudly; a **stale** one does not fail at all — the
macros it should define are simply undefined, and pdflatex prints them as
nothing. Both rounds were reported as "unfilled placeholders" in the abstract
and in the §X-G table, in a manuscript whose numbers were correct in git.

Two guards now exist:

1. `PreFACE.tex` asserts one late-added macro per generated file
   (`\prefaceAssertFresh`). A stale `results/` now **stops the build** and names
   the generator to rerun. There is no supplement: every generated number is
   typeset in `PreFACE.tex` itself, so one guard list covers all of them. Each
   sentinel must name a macro the
   generator added *recently*: the list once asserted `prefaceNbrSATd`, which
   predated the J macros by three commits, so a `results/` stale at that
   generation passed the guard while every J macro in the abstract rendered
   blank. That is the third round this guard failed to catch.
2. `MANIFEST.sha256` records the checksum of every file here, so a copy that has
   drifted from the tree it was taken from can be detected without a build.

## What the manuscript reads

| File | Written by | From |
|---|---|---|
| `preface-numbers.tex` | `make_numbers.py` | `runs.csv`, `curves_runs.csv`, `caching_runs.csv`, `lambda.json`, `nominal_satd.csv` |
| `preface-learned.tex` | `make_learned_numbers.py` | `learned/learned_runs.csv` |
| `preface-nfd.tex` | `make_nfd_table.py` | `curves_runs.csv` |
| `preface-wake.tex` | `make_wake_numbers.py` | `wake/wake_runs.csv` |
| `preface-burst.tex` | `make_burst_numbers.py` | `burst/burst_runs.csv` |
| `preface-worlds.tex` | `make_worlds_table.py` | `worlds_runs.csv` |
| `preface-referee.tex` | `make_referee_numbers.py` | `contention/contention_runs.csv`, `delay_percentiles/curves_runs.csv` |
| `preface-energy.tex` | `make_energy_numbers.py` | published per-state currents + `harness.BASE`; **no campaign input** |
| `preface-stopping.tex` | `make_stopping_numbers.py` | `stopping/*.log` (per-probe event logs, `--probeLogFile`), `stopping_runs.csv`, `curves_runs.csv` |
| `preface-data.tex` | `tools/inline_data.py` | `../data/*.csv` (the plotted tables, inlined) |

`../data/*.csv` is itself produced by `make_paper_csvs.py` and
`make_curves_caching.py` from `runs.csv` and the two mcrank CSVs below.

## Layout

```
results/
├── preface-*.tex              what PreFACE.tex \inputs  (9 files)
├── README.md                this file
├── MANIFEST.sha256          checksums of everything below
└── provenance/
    ├── generators/          harness.py, make_*.py, run_*.py, inline_data.py,
    │                        unpack_mcrank.py
    └── campaign/            the raw runs the generators read
        ├── runs.csv, curves_runs.csv, caching_runs.csv, worlds_runs.csv,
        │   nominal_satd.csv, lambda.json, caching_lambda.json,
        │   worlds_lambda.json
        ├── learned/, wake/, contention/, delay_percentiles/
        └── mcrank.csv, mcrank_worlds.csv
```

### The rank histograms are stored consolidated

The campaign emits these as one 50-line text file per (budget, arm, seed) -- 236
files, which were 87% of this directory's file count and under half its bytes.
They are stored here as `mcrank.csv` and `mcrank_worlds.csv`, keyed
`budget,arm,seed,rank,count`.

The transform is lossless: all 236 originals reproduce byte for byte, verified
against the live campaign tree. `make_paper_csvs.py` expects the directory form,
so restore it first if you need to rebuild `../data/*.csv`:

```
python3 provenance/generators/unpack_mcrank.py           # rebuild the directories
python3 provenance/generators/unpack_mcrank.py --check   # verify, write nothing
```

## Tracing a number

Take `\prefaceNlearnFloorHRSigma`, the +4.3σ hit-rate margin in the abstract:

1. `preface-learned.tex` — `\newcommand{\prefaceNlearnFloorHRSigma}{+4.3}`
2. `provenance/generators/make_learned_numbers.py` computes it
3. `provenance/campaign/learned/learned_runs.csv` holds the runs
4. `provenance/generators/run_learned.py` (config `estimated_floor`) produced them

The arithmetic, over 5 traffic seeds on one producer population:

```
PreFACE HR = 0.3510 (sem 0.0047)   FRESH HR = 0.3122 (sem 0.0078)
sigma = (0.3510-0.3122)/sqrt(0.0047^2+0.0078^2) = +4.3
rel   = 100*(0.3510/0.3122 - 1)                 = +12.4
```

## Regenerating

`provenance/generators/` is an **archival copy**. The live scripts are
`results/paper/` at the repository root, and they resolve their own paths
relative to that location, so run them there:

```
python3 results/paper/make_learned_numbers.py     # or whichever generator
```

Then refresh this directory's copies and checksums. No simulation re-run is
needed — the campaign data is committed. Re-running the campaign itself needs
the ndnSIM binary and takes hours per sweep.

## Two numbers with no data behind them

Stated here because the manuscript advertises per-figure provenance, and these
are the exceptions:

- **§X-A, the shared-price comparison** — "at λ=1.59 FRESH spends 4.55 probes
  per slot against PreFACE's 1.98 … 0.598 against 0.499 … 2.3× the energy". No
  FRESH run at λ ≈ 1.59 exists in any CSV here; the calibrated FRESH price is
  12.21 and every FRESH row was run at it. PreFACE's 1.98 also does not match the
  nominal 2.16. These were removed from the abstract for that reason.
- **§XI, the fairness pair** — head satisfaction 0.577 against 0.297 at the
  tail, in three places. No head/tail satisfaction data is held here. (`0.297`
  does appear as `\prefaceNnomHRFresh`, but that is a *hit rate* that coincidentally
  shares the value — do not wire it up.)

Either run the missing configurations or reword the claims before submission.
