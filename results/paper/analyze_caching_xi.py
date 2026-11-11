"""Summarise run_caching_xi.py: per (xi, channel, point), CALU against LU and against the best rival.

    python3 analyze_caching_xi.py
"""
from __future__ import annotations

import csv
import statistics as st
from collections import defaultdict

from harness import OUT

RIVALS = ("cfpc", "pfc", "lru", "lfu")


def main():
    by = defaultdict(dict)
    for r in csv.DictReader(open(OUT / (__import__("sys").argv[1] if len(__import__("sys").argv) > 1 else "caching_xi_runs.csv"))):
        if r["rc"] == "0":
            by[(float(r["xi"]), float(r["lo"]), float(r["hi"]), r["point"], r["rule"])][r["seed"]] = r

    def cmp(c, a, b, m):
        A, B = by[(*c, a)], by[(*c, b)]
        d = [float(A[s][m]) - float(B[s][m]) for s in sorted(set(A) & set(B))]
        se = st.stdev(d) / len(d) ** 0.5
        ma, mb = (st.mean(float(x[m]) for x in v.values()) for v in (A, B))
        return f"{100 * (ma / mb - 1):+6.1f}% ({st.mean(d) / se if se else 0:+5.1f})"

    cells = sorted({k[:4] for k in by}, key=lambda c: (c[1], c[3], c[0]))
    print(f"{'channel':>11} {'pt':>4} {'xi':>5} | " + " | ".join(
        f"{m}: CALU-LU        CALU-best" for m in ("SAT", "HR", "J")))
    for c in cells:
        out = []
        for m in ("SAT", "HR", "J"):
            best = max(RIVALS, key=lambda r: st.mean(float(x[m]) for x in by[(*c, r)].values()))
            out.append(f"{cmp(c, 'calu', 'lu', m)} {cmp(c, 'calu', best, m)} {best:<4}")
        print(f"{c[1]:>4}-{c[2]:<5} {c[3]:>4} {c[0]:+5.1f} | " + " | ".join(out))


if __name__ == "__main__":
    main()
