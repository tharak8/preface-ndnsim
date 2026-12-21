import csv, collections, statistics as st
from pathlib import Path
H = Path(__file__).resolve().parent
d = collections.defaultdict(list)
for x in csv.DictReader(open(H / "runs.csv")):
    if x["rc"] == "0": d[(x["variant"], x["row"], float(x["X"]), x["rule"])].append(x)
R = ("calu", "lu", "lru", "lfu", "cfpc", "pfc")
m = lambda v, k: st.mean(float(y[k]) for y in v) if v else float("nan")
for var in ("fwd", "fwd_rd"):
    print(f"\n######## {var}")
    for row in ("cap", "link", "skew"):
        xs = sorted({k[2] for k in d if k[0] == var and k[1] == row})
        for met in ("SAT", "HR"):
            print(f"  [{row}] {met}  x | " + " ".join(f"{r:>6s}" for r in R) + " | CALU vs next | E range")
            for x in xs:
                v = {r: m(d[(var, row, x, r)], met) for r in R}
                e = [m(d[(var, row, x, r)], "mean_energy_per_slot") for r in R]
                nb = max(R[1:], key=lambda r: v[r])
                print(f"      {x:5.2f} | " + " ".join(f"{v[r]:6.3f}" for r in R) + f" | {100*(v['calu']/v[nb]-1):+5.1f}% vs {nb:4s} | {min(e):.3f}-{max(e):.3f}")
