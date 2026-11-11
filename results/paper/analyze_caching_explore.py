"""Summarise run_caching_explore.py: per grid cell, CALU and LU against the best rival.

For each (nProducers, channel, point) cell and metric, the margin is the relative gain of the
rule over the best of the rivals (CFPC, PFC, LRU, LFU) at that cell, with a seed-paired
standard error against that rival. Prints one table; the paper reports the whole grid.

    python3 analyze_caching_explore.py
"""
from __future__ import annotations

import csv
import statistics as st
from collections import defaultdict

from harness import OUT

RIVALS = ("cfpc", "pfc", "lru", "lfu")
METRICS = ("SAT", "HR", "J")


def main():
    by = defaultdict(dict)
    for r in csv.DictReader(open(OUT / "caching_explore_runs.csv")):
        if r["rc"] == "0":
            by[(int(r["n"]), float(r["lo"]), float(r["hi"]), r["point"], r["rule"])][r["seed"]] = r
    cells = sorted({k[:4] for k in by})
    print(f"{'n':>4} {'channel':>11} {'pt':>4} | " + " | ".join(
        f"{m}: CALU vs best (sig)   LU vs best (sig)" for m in METRICS))
    for c in cells:
        out = []
        for m in METRICS:
            mean = {r: st.mean(float(x[m]) for x in by[(*c, r)].values())
                    for r in RIVALS + ("lu", "calu") if by.get((*c, r))}
            best = max(RIVALS, key=lambda r: mean.get(r, -1))
            for rule in ("calu", "lu"):
                A, B = by[(*c, rule)], by[(*c, best)]
                d = [float(A[s][m]) - float(B[s][m]) for s in sorted(set(A) & set(B))]
                se = st.stdev(d) / len(d) ** 0.5 if len(d) > 1 else 0
                rel = 100 * (mean[rule] / mean[best] - 1) if mean[best] else 0
                out.append(f"{rel:+6.1f}% ({st.mean(d) / se if se else 0:+5.1f}) vs {best:<4}")
        print(f"{c[0]:>4} {c[1]:>4}-{c[2]:<5} {c[3]:>4} | " + " | ".join(
            "  ".join(out[i:i + 2]) for i in range(0, len(out), 2)))


if __name__ == "__main__":
    main()
