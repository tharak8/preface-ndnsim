import csv
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

rows = list(csv.DictReader(open("chain_vs_sim.csv")))
data = defaultdict(lambda: defaultdict(list))
for r in rows:
    data[(r["sweep"], r["src"])]["x"].append(float(r["x"]))
    for m in ("E", "SAT", "HR", "J"):
        data[(r["sweep"], r["src"])][m].append(float(r[m]))
        data[(r["sweep"], r["src"])]["se" + m].append(float(r["se" + m]))

sweeps = [("lam", r"energy price $\lambda$"), ("cap", r"CS size $C$"),
          ("T_D", r"period $T_D$ (minislots)"), ("z", r"Zipf skew $z$")]
metrics = [("SAT", "SAT (15)"), ("HR", "HR (16)"), ("J", "J (17)"), ("E", r"$E^\pi$ (14b), probes/minislot")]
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(4, 4, figsize=(15, 11.5), constrained_layout=True)
errs = []; zs = []
for j, (sw, xl) in enumerate(sweeps):
    c, s = data[(sw, "chain")], data[(sw, "sim")]
    for i, (m, yl) in enumerate(metrics):
        a = ax[i, j]
        a.plot(c["x"], c[m], "-", color="#2a6fdb", lw=2, label="Markov chain, eqs. (13)–(17)")
        a.errorbar(s["x"], s[m], yerr=[2 * e for e in s["se" + m]], fmt="o", ms=8, mfc="white",
                   mec="#d9480f", mew=1.8, ecolor="#d9480f", capsize=3,
                   label="simulation, 10$^6$ periods (±2 s.e.)")
        a.grid(alpha=0.25)
        if i == 3: a.set_xlabel(xl)
        if j == 0: a.set_ylabel(yl)
        for cv, sv, e in zip(c[m], s[m], s["se" + m]):
            if cv > 1e-9: errs.append(abs(sv - cv) / cv); zs.append(abs(sv - cv) / e if e > 0 else 0)
ax[0, 0].legend(loc="upper right", frameon=False)
fig.suptitle("PreFACE: Markov chain (analysis) vs. simulation — N=4 items, K=2, γ=0.6, "
             "base point C=2, T_D=8, z=0.8, λ=0", fontsize=12)
fig.savefig("chain_vs_sim.pdf"); fig.savefig("chain_vs_sim.png", dpi=110)
import statistics
print(f"points={len(errs)} mean rel err={100*statistics.mean(errs):.2f}% max={100*max(errs):.2f}%  |gap|/se: mean={statistics.mean(zs):.2f} max={max(zs):.2f}  within 2se: {sum(z<=2 for z in zs)}/{len(zs)}")
