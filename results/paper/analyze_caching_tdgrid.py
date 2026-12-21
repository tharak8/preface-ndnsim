"""Summarize run_caching_tdgrid.py: CALU's seed-paired gain over LU and the best rival per point,
with each rule's realized energy so a gain bought with energy shows.

    python3 analyze_caching_tdgrid.py explore|calu|<confirm csv>
"""
import csv
import math
import statistics as st
import sys
from collections import defaultdict

from harness import OUT

grid = sys.argv[1] if len(sys.argv) > 1 else "explore"
RIVALS = ["lru", "lfu", "cfpc", "pfc"]
by = defaultdict(dict)
for r in csv.DictReader(open(OUT / (f"caching_tdgrid_{grid}_runs.csv" if grid in ("explore", "calu") else grid))):
    if r["rc"] != "0":
        continue
    pt = (r["channel"], int(r["TD"]), int(r["C"]), float(r["z"]))
    by[(pt, r["rule"])][r["seed"]] = dict(
        SAT=float(r["SAT"]), HR=float(r["HR"]), J=float(r["J"]) / float(r["issued"]) / pt[1],
        E=float(r["mean_energy_per_slot"]))


def mean(pt, rule, k):
    v = [m[k] for m in by[(pt, rule)].values()]
    return st.mean(v) if v else float("nan")


def paired(pt, a, b, k):
    A, B = by[(pt, a)], by[(pt, b)]
    d = [100 * (A[s][k] - B[s][k]) / B[s][k] for s in sorted(set(A) & set(B)) if B[s][k]]
    if len(d) < 2:
        return float("nan"), float("nan")
    return st.mean(d), st.stdev(d) / math.sqrt(len(d))


pts = sorted({pt for pt, _ in by})
print(f"{'ch':>4} {'T_D':>5} {'C':>3} {'z':>4} | {'HR calu':>7} {'E calu':>6} {'E best':>6} | "
      f"{'SAT vs best':>18} {'HR vs best':>18} {'J vs best':>18} | {'SAT vs LU':>12}")
for pt in pts:
    avail = [r for r in RIVALS if by[(pt, r)]]
    if not by[(pt, "calu")] or not avail:
        continue
    out = []
    for k in ["SAT", "HR", "J"]:
        best = max(avail, key=lambda r: mean(pt, r, k))
        g = paired(pt, "calu", best, k)
        out.append(f"{g[0]:+6.1f}+-{g[1]:3.1f} {best:>5}")
    bestJ = max(avail, key=lambda r: mean(pt, r, "J"))
    glu = paired(pt, "calu", "lu", "SAT")
    print(f"{pt[0]:>4} {pt[1]:>5} {pt[2]:>3} {pt[3]:>4} | {mean(pt,'calu','HR'):7.4f} "
          f"{mean(pt,'calu','E'):6.3f} {mean(pt,bestJ,'E'):6.3f} | {' '.join(out)} | "
          f"{glu[0]:+5.1f}+-{glu[1]:3.1f}")
