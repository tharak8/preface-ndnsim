"""Pivot results/paper/runs.csv into python_code/2026_Forwarding/data/*.csv.

Only the columns the campaign actually produces are overwritten; every other column in each
file is preserved. That matters because those files also carry series this simulator does not
generate -- Y_learned_* (the online estimators, which are not implemented here) and
Y_*_analytical (closed-form predictions, which are theory and not simulator output at all).
Silently zeroing them would blank curves in the manuscript; mixing them with ndnSIM columns
without saying so would misreport provenance. data/PROVENANCE.json records, per file, which
columns came from which simulator.

Error convention follows preface/metrics.py: Y_*_error is the standard error of the mean (what
Section IX-B says it is), Y_*_ci95 the Student-t 95% half-width.

    python3 make_paper_csvs.py            # every figure present in runs.csv
    python3 make_paper_csvs.py --dry-run  # report what would change, write nothing
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics as st
import subprocess
from collections import defaultdict
from datetime import date

from harness import OUT, REPO, SEEDS, WORLD_SEED, WORLD_SEEDS, binary
from spec import BUDGET_LEVELS, ENERGY_X, arms_of

DATA = REPO / "python_code" / "2026_Forwarding" / "data"

# (figure, metric) -> (target csv, X column). Every target keeps its other columns.
TARGETS = {
    ("energy", "SAT"): ("2026_1forwarding_SAT_energy.csv", "X_energy_budget"),
    ("energy", "RToF"): ("2026_1forwarding_RToF_energy.csv", "X_energy_budget"),
    ("producers", "SAT"): ("2026_1forwarding_SAT_producers.csv", "X_num_producers"),
    ("producers", "HR"): ("2026_1forwarding_HR_producers.csv", "X_num_producers"),
    ("producers", "RToF"): ("2026_1forwarding_RToF_producers.csv", "X_num_producers"),
    ("producers_fixedratio", "SAT"): ("2026_1forwarding_SAT_producers_fixedratio.csv", "X_num_producers"),
    ("producers_fixedratio", "HR"): ("2026_1forwarding_HR_producers_fixedratio.csv", "X_num_producers"),
    ("cache", "SAT"): ("2026_1forwarding_SAT_cache_matched_lu.csv", "X_cache_capacity"),
    ("cache", "HR"): ("2026_1forwarding_HR_cache_matched_lu.csv", "X_cache_capacity"),
    ("cache", "RToF"): ("2026_1forwarding_RToF_cache_matched_lu.csv", "X_cache_capacity"),
    # fig:cache's LRU half -- the same axis under the retention rule the other sweeps use
    ("cache_lru", "SAT"): ("2026_1forwarding_SAT_cache_matched.csv", "X_cache_capacity"),
    ("cache_lru", "HR"): ("2026_1forwarding_HR_cache_matched.csv", "X_cache_capacity"),
    ("cache_lru", "RToF"): ("2026_1forwarding_RToF_cache_matched.csv", "X_cache_capacity"),
    # the two axes Section VII quotes numbers from without plotting them in the short paper
    ("skew", "SAT"): ("2026_1forwarding_SAT_skew.csv", "X_zipf_skew"),
    ("skew", "HR"): ("2026_1forwarding_HR_skew.csv", "X_zipf_skew"),
    ("gamma", "SAT"): ("2026_1forwarding_SAT_gamma.csv", "X_request_rate"),
    ("gamma", "RToF"): ("2026_1forwarding_RToF_gamma.csv", "X_request_rate"),
}

# figures whose X axis was redefined when the model moved to one transmission per minislot
REGRID = {"energy": ENERGY_X}
# figures whose analytical columns no campaign regenerates: blanked rather than left at the
# reference model's B = 5 values
NO_ANALYTICAL = {"producers_fixedratio"}

# Student-t 95% two-sided critical values by df; 10 seeds -> df=9 -> 2.262.
_T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306,
        9: 2.262, 10: 2.228, 14: 2.145, 19: 2.093, 29: 2.045}


def agg(vals):
    """(mean, SEM, t-based 95% CI half-width) -- preface/metrics.py::error_pair's convention."""
    n = len(vals)
    if n == 1:
        return vals[0], 0.0, 0.0
    mean, sd = st.mean(vals), st.stdev(vals)
    sem = sd / math.sqrt(n)
    return mean, sem, _T95.get(n - 1, 1.96) * sem


def normx(v):
    """Normalise an X value to one string form.

    The runner writes X exactly as the spec lists it ("0.0", "0.05") while the released CSVs
    carry their own formatting ("0", "0.05"), so the two sides have to be reduced to a common
    key or a fractional axis silently finds no runs.
    """
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    return str(int(f)) if f == int(f) else ("%g" % f)


def load_runs():
    rows = list(csv.DictReader(open(OUT / "runs.csv")))
    bad = [r for r in rows if r["rc"] != "0"]
    if bad:
        print(f"WARNING: {len(bad)} failed runs excluded (rc != 0)")
    by = defaultdict(list)
    for r in rows:
        if r["rc"] == "0":
            by[(r["figure"], normx(r["X"]), r["arm"])].append(r)
    return by


# Column stem per arm: the NFD strategies get a short stem the plot macros can name
# (tools/inline_data.py strips non-letters). BestRoute stands for BestRoute/Multicast/ASF.
COL = {"best-route": "br"}
# BestRoute has no deadline and serves stale requests after their period ends; its satisfaction
# column is SATd, so that every arm's satisfaction counts in-time deliveries (for the others
# SATd = SAT, Section res-setup).
FIELD = {("best-route", "SAT"): "SATd"}
ADDED_ARMS = ("best-route",)   # arms whose columns are created when the released CSV lacks them


def update_sweep(figure, metric, by, dry):
    fname, xcol = TARGETS[(figure, metric)]
    path = DATA / fname
    if not path.exists():
        print(f"  skip {fname}: not in data/")
        return None
    rows = list(csv.DictReader(open(path)))
    header = list(rows[0].keys())
    owned = []
    if figure in REGRID and [normx(r[xcol]) for r in rows] != [normx(x) for x in REGRID[figure]]:
        # The axis itself changed meaning (probe budget B -> energy target E*), so the released
        # rows are re-keyed onto the new grid, and every column this campaign does not produce
        # is blanked: a reference-model value measured at B is not a value at E*. The analytical
        # columns are refilled by make_analytical.py.
        grid = REGRID[figure]
        assert len(grid) == len(rows), (fname, len(grid), len(rows))
        for r, x in zip(rows, grid):
            for col in header:
                if col != xcol:
                    r[col] = "nan"
            r[xcol] = repr(x)
        print(f"  {fname}: re-gridded onto {grid}")
    # Only arms that actually have runs are substituted; an arm with none keeps the reference
    # model's column, and PROVENANCE.json records which is which.
    if figure in NO_ANALYTICAL:
        for r in rows:
            for col in header:
                if "analytical" in col:
                    r[col] = "nan"
    arms = [a for a in arms_of(figure) if any(k[0] == figure and k[2] == a for k in by)]
    for arm in arms:
        if arm in ADDED_ARMS:
            for suf in ("", "_error", "_ci95"):
                col = f"Y_{COL.get(arm, arm)}{suf}"
                if col not in header:
                    header.append(col)
                    for r in rows:
                        r[col] = "nan"
    for r in rows:
        x = normx(r[xcol])
        for arm in arms:
            runs = by.get((figure, x, arm))
            if not runs:
                raise SystemExit(f"{fname}: no ndnSIM runs for X={x} arm={arm} -- the sweep "
                                 f"does not cover this figure's released X grid")
            mean, sem, ci = agg([float(v[FIELD.get((arm, metric), metric)]) for v in runs])
            stem = COL.get(arm, arm)
            for col, val in ((f"Y_{stem}", mean), (f"Y_{stem}_error", sem),
                             (f"Y_{stem}_ci95", ci)):
                if col in header:
                    r[col] = repr(val)
                    owned.append(col)
    if not dry:
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=header)
            w.writeheader()
            w.writerows(rows)
    print(f"  {fname}: {len(rows)} rows, ndnSIM columns {sorted(set(owned))}")
    return sorted(set(owned))


def update_mcrank(dry):
    """Measured probes per producer, averaged over seeds, one column per (arm, level).

    The column semantics change here and the caption has to say so: the released file held
    the *admitted* budget M_c as an expectation over 300 world redraws, while a packet-level
    run reports the probes it actually spent in one world.
    """
    path = DATA / "2026_1forwarding_Mc_rank.csv"
    rows = list(csv.DictReader(open(path)))
    header = list(rows[0].keys())
    # Fig. 3 is averaged over independent producer populations, so it can carry the same
    # between-population error bar every other population-averaged claim carries. The spread
    # is the quantity the figure is about -- which contents clear the threshold is fixed by
    # each population's own draw -- so reporting the mean without it understated what is
    # known. One _err column per plotted series, standard error of the mean over the balanced
    # panel, appended once and then rewritten in place like the means.
    # guard against re-running: an already-appended _err column must not grow an _err_err
    for _c in list(header):
        if _c.startswith("Y_") and not _c.endswith("_err") and f"{_c}_err" not in header:
            header.append(f"{_c}_err")
    owned = []
    # Prefer the world-averaged runs. Which contents clear the threshold is fixed by the
    # world's per-producer draw and is identical across traffic seeds, so a single-world curve
    # is a step function of that one draw; averaging over populations is what makes the rank
    # trend visible, and is what the reference's expected_M does with 300 redraws.
    excluded = {}
    src, seeds = (OUT / "mcrank_worlds", WORLD_SEEDS)
    if not src.exists():
        src, seeds = (OUT / "mcrank", SEEDS)
        print(f"  note: falling back to the single-world mcrank runs in {src.name}")

    # Balanced panel: every curve is averaged over the SAME populations. Some runs crash (see
    # docs/CORRECTNESS.md), and the populations that crash are not a random subset -- they run
    # 0.03-0.04 higher on SAT at the budgets where they do complete, i.e. they are the easier
    # worlds. Dropping them from only the affected curve would move that curve relative to the
    # others for a reason that has nothing to do with the policy. Intersecting first means the
    # remaining bias (the panel is slightly harder than the full draw) applies to every curve
    # equally, leaving the PreFACE-vs-FRESH comparison the figure actually makes untouched.
    have = None
    for level in BUDGET_LEVELS:
        for arm in ("proposed", "fresh"):
            got = {s for s in seeds if (src / f"{level}_{arm}_s{s}.txt").exists()}
            have = got if have is None else (have & got)
    dropped = [s for s in seeds if s not in have]
    if dropped:
        print(f"    balanced panel: {len(have)} of {len(seeds)} populations used across every "
              f"curve; dropped {dropped} (crashed in at least one level/arm)")
        excluded["dropped_populations"] = dropped
    seeds = sorted(have)
    for level in BUDGET_LEVELS:
        for arm in ("proposed", "fresh"):
            col = f"Y_{arm}_{level}"
            if col not in header:
                continue
            per_rank = defaultdict(list)
            missing = []
            for seed in seeds:
                f = src / f"{level}_{arm}_s{seed}.txt"
                if not f.exists():
                    # A run that crashed writes no probe-count file. Average over the
                    # populations that did complete and say how many, rather than failing the
                    # whole pivot or quietly reporting a thinner mean as if it were full.
                    missing.append(seed)
                    continue
                for line in f.read_text().split("\n"):
                    if line.strip():
                        rank, probes = line.split()
                        per_rank[int(rank)].append(float(probes))
            if missing:   # should not happen after the intersection above
                raise SystemExit(f"{level}/{arm}: missing {missing} after balancing")
            if not per_rank:
                raise SystemExit(f"no usable runs for {level}/{arm} in {src.name}")
            for r in rows:
                vals = per_rank[int(float(r["X_rank"]))]
                r[col] = repr(st.mean(vals))
                # SEM over populations; a single population leaves it undefined, not zero.
                r[f"{col}_err"] = repr(st.stdev(vals) / (len(vals) ** 0.5)) if len(vals) > 1 else ""
            owned.append(col)
            owned.append(f"{col}_err")
    if not dry:
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=header)
            w.writeheader()
            w.writerows(rows)
    if excluded:
        print(f"    excluded populations recorded in PROVENANCE.json")
    update_mcrank.excluded = excluded
    print(f"  Mc_rank.csv: {len(rows)} ranks from {src.name} "
          f"({len(seeds)} {'worlds' if src.name.endswith('worlds') else 'seeds'}), "
          f"ndnSIM columns {owned}")
    return owned


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    by = load_runs()
    figures = {k[0] for k in by}
    print(f"figures in runs.csv: {sorted(figures)}")

    prov_path = DATA / "PROVENANCE.json"
    prov = json.loads(prov_path.read_text()) if prov_path.exists() else {}
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    stamp = dict(simulator="ndnSIM (this repo)", binary=binary().name, commit=commit,
                 date=str(date.today()), seeds=SEEDS, world_seed=WORLD_SEED)

    for (figure, metric) in TARGETS:
        if figure in figures:
            cols = update_sweep(figure, metric, by, a.dry_run)
            if cols:
                prov[TARGETS[(figure, metric)][0]] = dict(stamp, ndnsim_columns=cols)
    if "mcrank" in figures:
        cols = update_mcrank(a.dry_run)
        prov["2026_1forwarding_Mc_rank.csv"] = dict(
            stamp, ndnsim_columns=cols,
            note="measured probes spent per rank, averaged over producer populations; NOT "
                 "the reference's 300-draw expectation of the admitted budget M_c",
            excluded_populations=getattr(update_mcrank, "excluded", {}))

    if not a.dry_run:
        prov_path.write_text(json.dumps(prov, indent=2, sort_keys=True))
        print(f"wrote {prov_path}")
        print("next: cd python_code/2026_Forwarding && python3 tools/inline_data.py")


if __name__ == "__main__":
    main()
