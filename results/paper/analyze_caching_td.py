"""Summarize run_caching_td.py: per (channel, T_D) each rule's means, and CALU's seed-paired gain."""
import csv
import math
import statistics as st
from collections import defaultdict

from harness import OUT

RIVALS = ["lru", "lfu", "cfpc", "pfc"]
rows = [r for r in csv.DictReader(open(OUT / "caching_td_runs.csv")) if r["rc"] == "0"]
by = defaultdict(dict)  # (ch, td, rule) -> seed -> metrics
for r in rows:
    iss = float(r["issued"])
    by[(r["channel"], int(r["TD"]), r["rule"])][r["seed"]] = dict(
        SAT=float(r["SAT"]), HR=float(r["HR"]), J=float(r["J"]) / iss / int(r["TD"]),
        E=float(r["mean_energy_per_slot"]))


def mean(ch, td, rule, k):
    v = [m[k] for m in by[(ch, td, rule)].values()]
    return st.mean(v) if v else float("nan")


def paired(ch, td, a, b, k):
    A, B = by[(ch, td, a)], by[(ch, td, b)]
    seeds = sorted(set(A) & set(B))
    if len(seeds) < 2:
        return float("nan"), float("nan")
    d = [100 * (A[s][k] - B[s][k]) / B[s][k] for s in seeds if B[s][k]]
    return st.mean(d), st.stdev(d) / math.sqrt(len(d))


for ch in ["op", "wide"]:
    tds = sorted({td for (c, td, _) in by if c == ch})
    if not tds:
        continue
    print(f"\n=== channel {ch} (C=6, T_L=T_D); J per request, normalized by T_D")
    print(f"{'T_D':>5} {'rule':>5} {'n':>3} {'SAT':>7} {'HR':>7} {'J/T_D':>7} {'E':>6}")
    for td in tds:
        for rule in RIVALS + ["lu", "calu"]:
            n = len(by[(ch, td, rule)])
            if n:
                print(f"{td:>5} {rule:>5} {n:>3} {mean(ch,td,rule,'SAT'):7.4f} "
                      f"{mean(ch,td,rule,'HR'):7.4f} {mean(ch,td,rule,'J'):7.4f} "
                      f"{mean(ch,td,rule,'E'):6.3f}")
    print(f"\n  CALU gain, % (seed-paired mean +- s.e.)")
    print(f"{'T_D':>5} {'metric':>6} {'vs LU':>14} {'vs best rival':>22}")
    for td in tds:
        for k in ["SAT", "HR", "J"]:
            g_lu = paired(ch, td, "calu", "lu", k)
            avail = [r for r in RIVALS if by[(ch, td, r)]]
            if not avail:
                continue
            best = max(avail, key=lambda r: mean(ch, td, r, k))
            g_b = paired(ch, td, "calu", best, k)
            print(f"{td:>5} {k:>6} {g_lu[0]:+6.2f}+-{g_lu[1]:4.2f} "
                  f"{g_b[0]:+6.2f}+-{g_b[1]:4.2f} ({best})")
