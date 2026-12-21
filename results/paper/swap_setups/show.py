import csv, collections, statistics as st
from pathlib import Path
HERE = Path(__file__).resolve().parent; P = HERE.parent
mean = lambda v, k: st.mean(float(y[k]) for y in v if y.get(k) not in ("", None)) if v else float("nan")
sw = collections.defaultdict(list)
for x in csv.DictReader(open(HERE / "runs.csv")):
    if x["rc"] == "0": sw[(x["row"], float(x["X"]), x["arm"])].append(x)
# native fig 8
n8 = collections.defaultdict(list)
for x in csv.DictReader(open(P / "runs.csv")):
    if x["figure"] in ("case1_link", "case1_skew_e1", "case1_skew") and x["rc"] == "0":
        fig = "case1_skew_e1" if x["figure"] == "case1_skew" and x["arm"] in ("la", "best-route") else x["figure"]
        n8[(fig, float(x["X"]), x["arm"])].append(x)
n14 = collections.defaultdict(list)
for x in csv.DictReader(open(P / "caching_runs.csv")):
    if x["rc"] == "0": n14[(x["figure"], float(x["X"]), x["rule"])].append(x)

def table(title, rows, arms, src_n, src_s, metrics, rel_to):
    print(f"\n######## {title}")
    for row, xs in rows.items():
        for m in metrics:
            print(f"\n  [{row}] {m}:  x  | NATIVE " + " ".join(f"{a[:5]:>6s}" for a in arms) + " | SWAPPED " + " ".join(f"{a[:5]:>6s}" for a in arms) + " | lead native / swapped")
            for x in xs:
                vn = {a: mean(src_n.get((row, x, a), []), m) for a in arms}
                vs = {a: mean(src_s.get((row, x, a), []), m) for a in arms}
                def lead(v):
                    a0 = arms[0]; best = max((b for b in arms[1:]), key=lambda b: v[b])
                    return f"{100*(v[a0]/v[best]-1):+6.1f}% vs {best[:5]}"
                print(f"         {x:5.2f} | " + "  ".join(f"{vn[a]:5.3f}" for a in arms) + " | "
                      + "  ".join(f"{vs[a]:5.3f}" for a in arms) + f" | {lead(vn)} / {lead(vs)}")
        e = [mean(src_s.get((row, x, a), []), "mean_energy_per_slot") for x in xs for a in arms]
        print(f"  swapped energy/minislot over row: {min(e):.3f}-{max(e):.3f}")

table("FIG 8 (Case 1, E*=1): native N50/C200/g0.05  vs  swapped N100/C50/g0.02",
      {"case1_link": [0.5, 0.6, 0.7, 0.8, 0.9, 0.95], "case1_skew_e1": [0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.5]},
      ("proposed", "fresh", "la", "best-route"), n8, sw, ("SAT", "HR"), None)
table("FIG 14 (retention, matched energy): native N100/C50/g0.02  vs  swapped N50/C200/g0.05",
      {"cap_long": [1, 2, 3, 4, 6, 8, 10], "link_sweep": [0.35, 0.5, 0.65, 0.8], "skew_sweep": [0.2, 0.4, 0.6, 0.8, 1.0]},
      ("calu", "lu", "lru", "lfu", "cfpc", "pfc"), n14, sw, ("SAT", "HR"), None)
