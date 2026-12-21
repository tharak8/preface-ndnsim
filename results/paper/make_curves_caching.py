"""Pivot the curves and caching-suite runs into their data/*.csv files.

Kept separate from make_paper_csvs.py because these two figures are not arm-vs-arm sweeps:
fig:curves is a frontier traced by each scheme's own knob, and the caching figures carry five
retention rules times three metrics per row.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics as st
from collections import defaultdict

from harness import OUT, REPO, arm_label

DATA = REPO / "python_code" / "2026_Forwarding" / "data"
_T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 9: 2.262, 19: 2.093, 29: 2.045}


def agg(vals):
    n = len(vals)
    if n < 2:
        return (vals[0] if vals else float("nan")), 0.0, 0.0
    mean, sd = st.mean(vals), st.stdev(vals)
    sem = sd / math.sqrt(n)
    return mean, sem, _T95.get(n - 1, 1.96) * sem


def col(rows, field):
    return [float(r[field]) for r in rows if r.get(field) not in (None, "", "nan")]


def write(path, header, rows, dry):
    if dry:
        print(f"  [dry] {path.name}: {len(rows)} rows")
        return
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  {path.name}: {len(rows)} rows")


def do_curves(dry):
    src = OUT / "curves_runs.csv"
    if not src.exists():
        print("  curves: no runs yet")
        return
    by = defaultdict(list)
    for r in csv.DictReader(open(src)):
        if r["rc"] == "0":
            by[(arm_label(r), r["X"])].append(r)

    header = ["X_energy", "Y_SAT", "Y_SAT_error", "Y_HR", "Y_HR_error", "Y_J", "Y_J_error"]

    def rows_for(keys):
        out = []
        for k in keys:
            rs = by[k]
            e = st.mean(col(rs, "mean_energy_per_slot"))
            sat, sate, _ = agg(col(rs, "SAT"))
            hr, hre, _ = agg(col(rs, "HR"))
            # J is reported per issued request, the scale the objective is defined on
            jvals = [float(r["J"]) / float(r["issued"]) for r in rs if float(r["issued"])]
            j, je, _ = agg(jvals)
            out.append([repr(e), repr(sat), repr(sate), repr(hr), repr(hre), repr(j), repr(je)])
        return sorted(out, key=lambda r: float(r[0]))

    preface = [k for k in by if k[0] == "preface"]
    write(DATA / "2026_1forwarding_curve_preface.csv", header, rows_for(preface), dry)

    # BestRoute's own frontier, traced by its retransmission-suppression interval
    br = [k for k in by if k[0] == "best-route"]
    write(DATA / "2026_1forwarding_curve_nfd.csv", header, rows_for(br), dry)

    # the schemes at their defaults. BestRoute/Multicast/ASF coincide in this topology (one
    # next hop per name), so they are one point, not three; LA is the fourth scheme's default.
    deployed = [k for k in by if k[0] in ("multicast", "asf", "la")] + [("best-route", "10")]
    write(DATA / "2026_1forwarding_curve_points.csv", header,
          rows_for([k for k in deployed if k in by]), dry)


CACHING_FILES = {
    "retention_matched": ("2026_1caching_retention_matched.csv", "X_cache_capacity"),
    "cap_long": ("2026_1caching_cap_long.csv", "X_cache_capacity"),
    "cap_long_op": ("2026_1caching_cap_long_op.csv", "X_cache_capacity"),
    "link_sweep": ("2026_1caching_link_sweep.csv", "X_link_high"),
    "isolated_cap": ("2026_1caching_isolatedfig_cap.csv", "X_cache_capacity"),
    "isolated_link": ("2026_1caching_isolatedfig_link.csv", "X_link_high"),
    "skew_sweep": ("2026_1caching_skew_sweep.csv", "X_skew"),
}
RULES = ["lru", "lfu", "cfpc", "pfc", "lu", "calu"]
# the released files call delivered freshness J_norm; the scenario reports the same quantity
# (J per issued request) as RToF
METRICS = [("SAT", "SAT"), ("HR", "HR"), ("J_norm", "RToF")]


def do_caching(dry):
    src = OUT / "caching_runs.csv"
    if not src.exists():
        print("  caching: no runs yet")
        return
    by = defaultdict(list)
    for r in csv.DictReader(open(src)):
        if r["rc"] == "0":
            by[(r["figure"], r["X"], r["rule"])].append(r)
    lam_path = OUT / "caching_lambda.json"
    state = json.loads(lam_path.read_text()) if lam_path.exists() else {}
    lams, targets = state.get("lambdas", {}), state.get("targets", {})

    # A point whose target energy is ~0 is not a matched-energy comparison: the reference's
    # fixed price has abandoned everything there, so every rule is calibrated to spend nothing
    # and the row compares five rules at zero forwarding. That is a real property of the
    # operating point, not a failed run, but it must not be read as a retention result.
    degenerate = sorted(k for k, v in targets.items() if v < 0.05)
    if degenerate:
        print(f"  NOTE: {len(degenerate)} point(s) have ~zero target energy and so compare the "
              f"rules at no forwarding at all: {degenerate}")

    for fig, (fname, xcol) in CACHING_FILES.items():
        path = DATA / fname
        if path.exists():
            released = list(csv.DictReader(open(path)))
            header = list(released[0].keys())
        else:
            # a figure added after the release starts from its own sweep points
            xs = sorted({k[1] for k in by if k[0] == fig}, key=float)
            if not xs:
                continue
            released = [{xcol: x} for x in xs]
            header = [xcol]
        # a rule added after the files were released (PFC) gets its columns appended, so the
        # released columns keep their order and an older reader still finds them
        for rule in RULES:
            for outname, _ in METRICS:
                for suf in ("", "_error", "_ci95"):
                    h = f"Y_{rule}_{outname}{suf}"
                    if h not in header:
                        header.append(h)
            if f"Y_{rule}_lambda" not in header and f"Y_calu_lambda" in header:
                header.append(f"Y_{rule}_lambda")
        rows = []
        for old in released:
            xv = old[xcol]
            key_x = ("%g" % float(xv))
            row = {h: old.get(h, "nan") for h in header}
            have = False
            for rule in RULES:
                rs = by.get((fig, key_x, rule)) or by.get((fig, xv, rule))
                if not rs:
                    continue
                have = True
                for outname, field in METRICS:
                    m, e, c = agg(col(rs, field))
                    for suffix, v in ((f"Y_{rule}_{outname}", m),
                                      (f"Y_{rule}_{outname}_error", e),
                                      (f"Y_{rule}_{outname}_ci95", c)):
                        if suffix in header:
                            row[suffix] = repr(v)
                lk = f"Y_{rule}_lambda"
                if lk in header and f"{fig}:{key_x}:{rule}" in lams:
                    row[lk] = repr(lams[f"{fig}:{key_x}:{rule}"])
            if not have:
                print(f"  WARNING {fname}: no runs for X={xv}; row left as released")
            rows.append([row[h] for h in header])
        write(path, header, rows, dry)


# fig:retention plots CALU's gain over the best conventional rule at each point: the rival is
# re-chosen per point and metric, and the error bar is the seed-paired standard error of the
# difference, both as a percentage of that rival's mean.
GAIN_FILES = {
    "retention_matched": "2026_1caching_gain_cap.csv",
    "link_sweep": "2026_1caching_gain_link.csv",
    "skew_sweep": "2026_1caching_gain_skew.csv",
}
RIVALS = ["cfpc", "pfc", "lru", "lfu"]


def do_caching_gain(dry):
    src = OUT / "caching_runs.csv"
    if not src.exists():
        return
    by = defaultdict(dict)
    for r in csv.DictReader(open(src)):
        if r["rc"] == "0":
            by[(r["figure"], float(r["X"]), r["rule"])][r["seed"]] = r
    for fig, fname in GAIN_FILES.items():
        xs = sorted({k[1] for k in by if k[0] == fig})
        if not xs:
            print(f"  {fname}: no runs yet")
            continue
        tags = [n.replace("_", "") for n, _ in METRICS]
        header = ["X"] + [f"Y{t}{s}" for t in tags for s in ("", "error")] + \
                 [f"Y{t}rival" for t in tags]
        rows = []
        for x in xs:
            row, rivals = ["%g" % x], []
            for _, field in METRICS:
                mean = {r: st.mean(float(v[field]) for v in by[(fig, x, r)].values())
                        for r in RIVALS}
                best = max(RIVALS, key=mean.get)
                a, b = by[(fig, x, "calu")], by[(fig, x, best)]
                d = [float(a[s][field]) - float(b[s][field]) for s in sorted(set(a) & set(b))]
                row += [repr(100 * st.mean(d) / mean[best]),
                        repr(100 * st.stdev(d) / len(d) ** 0.5 / mean[best])]
                rivals.append(best)
            rows.append(row + rivals)
        write(DATA / fname, header, rows, dry)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    print("curves:")
    do_curves(a.dry_run)
    print("caching:")
    do_caching(a.dry_run)
    do_caching_gain(a.dry_run)
    if not a.dry_run:
        print("next: python3 tools/inline_data.py")


if __name__ == "__main__":
    main()
