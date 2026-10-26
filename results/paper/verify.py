"""Protocol checks to run before any ndnSIM number reaches the manuscript.

Each check is something that would otherwise be assumed. They are cheap next to the sweep
they guard, and every one of them has a plausible failure mode:

1. **Coverage** -- every X in the released data/*.csv has runs behind it, for both arms and
   all seeds. Without this, make_paper_csvs.py would silently leave a stale Python point in
   an otherwise-ndnSIM curve.
2. **Failed runs** -- any rc != 0 is reported, not averaged over.
3. **Realised energy** -- the calibrated arms must actually land on the target energy the
   figure claims they are matched at. `fig:cache` is captioned "at matched realized energy";
   if the two arms sit at different energies the comparison the figure makes is not the one
   the caption describes.
4. **The calibration shortcut** -- lambda is bisected at a short horizon (calibrate.py) and
   then used at the full one. This recalibrates one point at the full horizon and requires
   the two to agree, instead of taking it on faith.

    python3 verify.py               # checks 1-3 (fast, reads runs.csv)
    python3 verify.py --full-lambda # adds check 4 (~12 full-horizon runs)
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
from collections import defaultdict

from harness import BASE, OUT, REPO, SEEDS, WORLD_SEEDS, flags_for, run_sim
from spec import BUDGET_LEVELS, CACHE_X, ENERGY_X, FIGURES, TARGET_ENERGY_CACHE, arms_of

DATA = REPO / "python_code" / "2026_Forwarding" / "data"
XCOL = {"energy": ("2026_1forwarding_SAT_energy.csv", "X_energy_budget"),
        "producers": ("2026_1forwarding_SAT_producers.csv", "X_num_producers"),
        "cache": ("2026_1forwarding_HR_cache_matched_lu.csv", "X_cache_capacity")}
fails = []


def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg)
    if not ok:
        fails.append(msg)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full-lambda", action="store_true")
    a = ap.parse_args()

    rows = list(csv.DictReader(open(OUT / "runs.csv")))
    by = defaultdict(list)
    for r in rows:
        by[(r["figure"], r["X"], r["arm"])].append(r)
    figures = sorted({r["figure"] for r in rows})
    present = {f: sorted({r["arm"] for r in rows if r["figure"] == f}) for f in figures}
    for f in figures:
        absent = [a for a in arms_of(f) if a not in present[f]]
        if absent:
            print(f"note: {f} has no runs for arm(s) {absent} -- those columns will keep "
                  f"their existing values, which this campaign did not generate")
    print(f"runs.csv: {len(rows)} rows, figures {figures}\n")

    print("1. coverage against the released X grids")
    for fig in figures:
        if fig in XCOL:
            fname, xcol = XCOL[fig]
            # compare X numerically: run rows spell it "10" or "0.1" or "1.0"
            have = {(float(x), a) for (f, x, a) in by if f == fig}
            released = [float(r[xcol]) for r in csv.DictReader(open(DATA / fname))]
            missing = [x for x in released for arm in present[fig] if (x, arm) not in have]
            check(not missing, f"{fig}: all {len(released)} released X values covered"
                               + (f" (missing {sorted(set(missing))})" if missing else ""))
        # the mcrank figure's seed axis is the producer population, not the traffic seed
        want = WORLD_SEEDS if FIGURES[fig].get("seed_axis") == "world" else SEEDS
        for x in FIGURES[fig]["xs"]:
            for arm in present[fig]:
                got = {int(r["seed"]) for r in by.get((fig, str(x), arm), [])}
                miss = sorted(set(want) - got)
                if miss:
                    check(False, f"{fig} X={x} {arm}: missing seeds {miss}")

    print("\n2. failed runs")
    bad = [r for r in rows if r["rc"] != "0"]
    # The NFD PIT assertion is a known, documented crash confined to the mcrank slack budget
    # (docs/CORRECTNESS.md). Those runs are excluded by the balanced panel in
    # make_paper_csvs.py, so they are reported but do not fail the check; anything else does.
    known = [r for r in bad if "pit" in (r.get("error") or "").lower()
             and r["figure"].startswith("mcrank")]
    other = [r for r in bad if r not in known]
    if known:
        pops = sorted({int(r["seed"]) for r in known})
        print(f"  note   {len(known)} known NFD PIT-assertion crashes "
              f"({sorted({r['figure']+' '+r['X']+' '+r['arm'] for r in known})}, populations "
              f"{pops}); excluded via the balanced panel, see docs/CORRECTNESS.md")
    check(not other, f"{len(other)} unexpected failures"
                     + ("".join(f"\n         {r['figure']} X={r['X']} {r['arm']} s{r['seed']}: "
                                f"{r.get('error','')[:120]}" for r in other[:5]) if other else ""))

    print("\n3. realised energy at the calibrated points")
    targets = {"cache": {x: TARGET_ENERGY_CACHE for x in CACHE_X},
               "cache_lru": {x: TARGET_ENERGY_CACHE for x in CACHE_X},
               "energy": {x: x for x in ENERGY_X},
               "mcrank": dict(BUDGET_LEVELS)}
    for fig, tmap in targets.items():
        if fig not in figures:
            continue
        for x, target in tmap.items():
            got = {}
            for arm in ("proposed", "fresh"):
                runs = by.get((fig, str(x), arm), [])
                if runs:
                    got[arm] = st.mean(float(r["mean_energy_per_slot"]) for r in runs)
            if len(got) == 2:
                worst = max(abs(v - target) / target for v in got.values())
                gap = abs(got["proposed"] - got["fresh"])
                check(worst < 0.15 and gap < 0.15 * target,
                      f"{fig} X={x}: E = {got['proposed']:.3f} (PA) / {got['fresh']:.3f} (FR), "
                      f"target {target}")

    if a.full_lambda:
        print("\n4. calibration shortcut (short horizon vs full horizon)")
        table = json.loads((OUT / "lambda.json").read_text())
        key = f"cache:10:proposed"
        short = table[key]
        lo, hi = 0.0, 200.0
        for _ in range(14):
            mid = (lo + hi) / 2
            f = flags_for("proposed", mid, 1, cacheSize=10, cachePolicy="lu")
            e = run_sim(f).get("mean_energy_per_slot", float("nan"))
            lo, hi = (mid, hi) if e > TARGET_ENERGY_CACHE else (lo, mid)
        full = (lo + hi) / 2
        rel = abs(full - short) / short if short else float("inf")
        check(rel < 0.10, f"{key}: short-horizon lambda={short:.4f}, "
                          f"full-horizon lambda={full:.4f} ({rel*100:.1f}% apart)")

    # --- the campaign's other run files, each with the one check that matters for it ---
    import csv as _csv
    extra = {
        "curves_runs.csv": ("arm", "fig:curves"),
        "caching_runs.csv": ("rule", "fig:retention / fig:isolated"),
        "worlds_runs.csv": ("config", "tab:worlds"),
    }
    print("\n5. the other run files")
    for fname, (group, what) in extra.items():
        path = OUT / fname
        if not path.exists():
            print(f"  --     {fname}: not run yet ({what})")
            continue
        rs = list(_csv.DictReader(open(path)))
        bad = [r for r in rs if r["rc"] != "0"]
        pit = [r for r in rs if r.get("pit_detached_erases") not in (None, "", "0")]
        groups = sorted({r[group] for r in rs if r["rc"] == "0"})
        print(f"  ok     {fname}: {len(rs)} rows over {len(groups)} {group}s ({what})")
        check(not bad, f"{fname}: {len(bad)} failed runs")
        # The PIT guard is a repair, not a licence: a run that needed it is reported, so its
        # numbers can be judged rather than assumed sound.
        if pit:
            print(f"  note   {fname}: {len(pit)} runs needed the PIT double-erase guard "
                  f"(expected for the stock-NFD baselines, never for PrefaceStrategy)")

    print("\n" + ("ALL CHECKS PASSED" if not fails else f"{len(fails)} CHECK(S) FAILED"))
    raise SystemExit(1 if fails else 0)


if __name__ == "__main__":
    main()
