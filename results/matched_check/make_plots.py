"""Renders the 4 ndnSIM-vs-Python comparison figures from all_sweeps.csv +
python_side_full.json (+ per-producer probe-count dumps for mcrank). Reduced-scale
validation plots, not a reproduction of pacer_short.tex's own figures at paper scale --
see docs/CORRECTNESS.md."""
import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path("/Users/tharak/ndnSIM/results/matched_check")

ndnsim_rows = list(csv.DictReader(open(OUT / "all_sweeps.csv")))
python_rows = json.load(open(OUT / "python_side_full.json"))

ARM_COLOR = {"proposed": "tab:blue", "fresh": "tab:orange"}
ARM_LABEL = {"proposed": "oracle-PACER", "fresh": "FRESH"}


def ndnsim_agg(figure, metric):
    agg = defaultdict(list)
    for r in ndnsim_rows:
        if r["figure"] != figure or r["crashed"] == "True":
            continue
        val = r[metric]
        if val in ("", "nan"):
            continue
        agg[(float(r["X"]), r["arm"])].append(float(val))
    return agg


def python_series(figure, arm, metric):
    xs, ys = [], []
    for r in python_rows:
        if r["figure"] == figure and r["arm"] == arm:
            xs.append(r["X"])
            ys.append(r[metric])
    order = np.argsort(xs)
    return np.array(xs)[order], np.array(ys)[order]


def plot_metric(ax, figure, metric_ndnsim, metric_python, ylabel, xlabel):
    agg = ndnsim_agg(figure, metric_ndnsim)
    for arm in ("proposed", "fresh"):
        xs_py, ys_py = python_series(figure, arm, metric_python)
        ax.plot(xs_py, ys_py, "--", color=ARM_COLOR[arm], alpha=0.6,
                label=f"{ARM_LABEL[arm]} (Python, T=2000)")
        xs, means, stds, ns = [], [], [], []
        for (x, a), vals in sorted(agg.items()):
            if a != arm:
                continue
            xs.append(x)
            means.append(np.mean(vals))
            stds.append(np.std(vals) if len(vals) > 1 else 0.0)
            ns.append(len(vals))
        xs, means, stds = np.array(xs), np.array(means), np.array(stds)
        ax.errorbar(xs, means, yerr=stds, fmt="o-", color=ARM_COLOR[arm], capsize=3,
                    label=f"{ARM_LABEL[arm]} (ndnSIM)")
        for x, m, n in zip(xs, means, ns):
            if n < 2:
                ax.annotate(f"n={n}", (x, m), fontsize=7, alpha=0.6,
                            textcoords="offset points", xytext=(4, 4))
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(alpha=0.3)


# --- fig:cache ---
fig, axes = plt.subplots(1, 2, figsize=(10, 4))
plot_metric(axes[0], "cache", "SAT", "SAT_mean", "SAT", "cache capacity $C_H$")
plot_metric(axes[1], "cache", "HR", "HR_mean", "HR", "cache capacity $C_H$")
axes[0].legend(fontsize=8)
fig.suptitle("fig:cache -- SAT/HR vs. cache capacity (N=50, C=200, reduced T=2000 vs. paper's 20000)")
fig.tight_layout()
fig.savefig(OUT / "fig_cache.png", dpi=150)
plt.close(fig)

# --- fig:energy ---
fig, axes = plt.subplots(1, 2, figsize=(10, 4))
plot_metric(axes[0], "energy", "SAT", "SAT_mean", "SAT", "energy budget $B$ (probes/slot)")
plot_metric(axes[1], "energy", "HR", "HR_mean", "HR", "energy budget $B$ (probes/slot)")
axes[0].legend(fontsize=8)
fig.suptitle("fig:energy -- SAT/HR vs. energy budget (N=50, C_H=10, reduced T=2000)")
fig.tight_layout()
fig.savefig(OUT / "fig_energy.png", dpi=150)
plt.close(fig)

# --- fig:producers ---
fig, axes = plt.subplots(1, 2, figsize=(10, 4))
plot_metric(axes[0], "producers", "SAT", "SAT_mean", "SAT", "number of producers $N$")
plot_metric(axes[1], "producers", "HR", "HR_mean", "HR", "number of producers $N$")
axes[0].legend(fontsize=8)
fig.suptitle("fig:producers -- SAT/HR vs. catalogue size (C_H=10, reduced T=2000)")
fig.tight_layout()
fig.savefig(OUT / "fig_producers.png", dpi=150)
plt.close(fig)

# --- fig:mcrank (shape-only, see docs/CORRECTNESS.md for why not a magnitude match) ---
fig, ax = plt.subplots(figsize=(6, 4))
raw2 = OUT / "raw2"
for arm, color in (("proposed", "tab:blue"), ("fresh", "tab:orange")):
    d = raw2 / f"mcrank_cacheSize10_{arm}_s1"
    pf = d / "probe-counts.txt"
    if not pf.exists():
        continue
    ranks, counts = [], []
    for line in pf.read_text().splitlines():
        rk, cnt = line.split()
        ranks.append(int(rk))
        counts.append(int(cnt))
    ax.plot(ranks, counts, "o-", color=color, label=f"{ARM_LABEL[arm]} (ndnSIM, whole-run total)")
ax.set_xlabel("popularity rank $k$")
ax.set_ylabel("probes sent (whole run, seed 1)")
ax.set_yscale("log")
ax.legend(fontsize=8)
ax.grid(alpha=0.3)
fig.suptitle("fig:mcrank -- shape only: does demand-weighting concentrate probes on\n"
             "popular content? (not a magnitude match to Mc_rank.csv -- see CORRECTNESS.md)")
fig.tight_layout()
fig.savefig(OUT / "fig_mcrank.png", dpi=150)
plt.close(fig)

print("Wrote fig_cache.png, fig_energy.png, fig_producers.png, fig_mcrank.png")
