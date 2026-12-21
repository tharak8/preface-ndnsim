"""fig:case1 -- Case 1 of the paper (infinite Content Store) in ndnSIM, with the model.

Reads the case1_* rows of runs.csv (run_grid.py; spec.py: cacheSize = CASE1_K > N, so the
store never fills) and, per (figure, X, arm), writes

  data/2026_1forwarding_case1_<axis>.csv   ndnSIM mean and standard error over traffic seeds
                                           of SAT, HR and J (the RToF field: freshness per
                                           issued request), and the model's value;
  results/preface-case1.tex                model error and PreFACE's lead per row.

The model line is Proposition prop:retention-td(c) at K >= N, i.e. Case 1 under the
one-transmission radio: analysis_finite_cs/model_phased.py with one common period, every item
of the catalogue admitted, at the lambda the point was calibrated to, on ndnSIM's own producer
population (read from a two-slot --probeLogFile run, as make_caching_model.py does), and at
ndnSIM's in-slot instants (Section res-model). FRESH's index carries no demand weight
(preface-strategy.cpp: rho = 1 when demandWeighted is false); its serving still counts rho.

    python3 make_case1.py
"""
from __future__ import annotations

import csv
import json
import math
import statistics as st
import subprocess
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PY = REPO / "python_code" / "2026_Forwarding"
sys.path.insert(0, str(PY / "analysis_finite_cs"))
sys.path.insert(0, str(PY))

from harness import OUT, binary, flags_for            # noqa: E402
from spec import FIGURES                              # noqa: E402
from model_phased import model                        # noqa: E402

NS_CLOCK = dict(th_hit=0.2027, th_probe=0.40, th_fetch=0.8885)
AXES = {"case1_energy": ("energy", "X_energy_target"),
        "case1_skew": ("skew", "X_zipf_skew"),
        "case1_gamma": ("gamma", "X_request_rate"),
        "case1_link": ("link", "X_link_quality"),
        "case1_skew_e1": ("skewceil", "X_zipf_skew")}
ARMS = ("proposed", "fresh")                  # the energy-matched arms, with a model line
# The baselines at their own energy (no price): LA, and BestRoute standing for
# BestRoute/Multicast/ASF, which coincide with one face per producer. BestRoute's satisfaction
# is SATd: it serves stale requests after their period, which the other arms abandon.
BASELINES = ("la", "best-route")
# the rows fig:case1 plots; the figure-wide model error and energy gap are over these only
# (the energy and load rows are still generated, for the record)
PLOTTED = ("case1_link", "case1_skew_e1", "case1_energy")
# LA and BestRoute take no price, so their runs do not depend on the energy target: the skew
# row at the ceiling reuses case1_skew's baseline runs, whose flags are identical
BASELINE_FROM = {"case1_skew_e1": "case1_skew"}
# plotted range: at z=0 (uniform popularity) PreFACE's popularity weights are all equal and it
# reduces to FRESH exactly, so the skew row starts at the first skewed point
X_MIN = {"case1_skew_e1": 0.2}
COL = {"best-route": "br"}
FIELD = {("best-route", "SAT"): "SATd"}
METRICS = (("SAT", "SAT"), ("HR", "HR"), ("J", "RToF"))   # paper name, runs.csv field


def world(fig, x):
    f = flags_for("proposed", 1.0, 1, **FIGURES[fig]["overrides"](x))
    with tempfile.TemporaryDirectory() as d:
        log = Path(d) / "h.log"
        f.update(nSlots=2, probeLogFile=log)
        subprocess.run([str(binary())] + [f"--{k}={v}" for k, v in f.items()],
                       capture_output=True, check=True)
        H = np.array([[float(v) for v in l.split()[1:]] for l in open(log) if l.startswith("H ")])
    return f, H[:, 1], H[:, 2], H[:, 3]


def predict(job):
    fig, x, lams = job
    f, d, beta, rho = world(fig, x)
    C, gamma, T = f["nConsumers"], f["gamma"], f["tdSlots"]
    q = rho / rho.sum()
    nu = 1 - (1 - gamma * q) ** C
    K = f["cacheSize"]
    assert K >= len(d), "Case 1 needs a store at least as large as the catalogue"
    out = {}
    for arm in ARMS:
        m = model(d, beta, rho, nu, T, K, lams[arm], 0, None,
                  wi=None if arm == "proposed" else 1.0, **NS_CLOCK)
        out[arm] = dict(SAT=m["SAT"], HR=m["HR"], J=m["J"])
    return fig, x, out


def main():
    lam = json.loads((OUT / "lambda.json").read_text())
    runs = defaultdict(list)
    for r in csv.DictReader(open(OUT / "runs.csv")):
        if r["rc"] == "0" and r["figure"] in AXES:
            runs[(r["figure"], r["X"], r["arm"])].append(r)
    jobs = []
    for fig in AXES:
        for x in FIGURES[fig]["xs"]:
            if all(runs.get((fig, str(x), a)) for a in ARMS):
                jobs.append((fig, x, {a: lam[f"{fig}:{x}:{a}"] for a in ARMS}))
    with ProcessPoolExecutor(max_workers=8) as pool:
        preds = {(fig, x): p for fig, x, p in pool.map(predict, jobs)}

    mac = {}
    allerr = defaultdict(list)
    allgap = []
    for fig, (axis, xcol) in AXES.items():
        rows, errs, leads, egap = [], defaultdict(list), defaultdict(list), []
        for x in FIGURES[fig]["xs"]:
            if (fig, x) not in preds or x < X_MIN.get(fig, -1e9):
                continue
            row = {xcol: x}
            sims = {}
            for arm in ARMS:
                rs = runs[(fig, str(x), arm)]
                for name, field in METRICS:
                    v = [float(r[field]) for r in rs]
                    mu = st.mean(v)
                    se = st.stdev(v) / math.sqrt(len(v)) if len(v) > 1 else 0.0
                    sims[arm, name] = mu
                    row[f"Y_{arm}_{name}"] = mu
                    row[f"Y_{arm}_{name}_error"] = se
                    mo = preds[fig, x][arm][name]
                    row[f"Y_{arm}_{name}_model"] = mo
                    if mu:
                        errs[name].append(abs(mo - mu) / mu)
                        if fig in PLOTTED:
                            allerr[name].append(abs(mo - mu) / mu)
            for arm in BASELINES:
                rs = runs.get((fig, str(x), arm)) or runs.get((BASELINE_FROM.get(fig), str(x), arm))
                if not rs:
                    continue
                stem = COL.get(arm, arm)
                for name, field in METRICS:
                    v = [float(r[FIELD.get((arm, name), field)]) for r in rs]
                    mu = st.mean(v)
                    sims[arm, name] = mu
                    row[f"Y_{stem}_{name}"] = mu
                    row[f"Y_{stem}_{name}_error"] = st.stdev(v) / math.sqrt(len(v)) if len(v) > 1 else 0.0
            for name, _ in METRICS:
                b = sims["fresh", name]
                if b:
                    leads[name].append(100 * (sims["proposed", name] - b) / b)
                b = sims.get(("la", name))
                if b:
                    leads["la" + name].append(100 * (sims["proposed", name] - b) / b)
            e = {a: st.mean(float(r["mean_energy_per_slot"]) for r in runs[(fig, str(x), a)]) for a in ARMS}
            egap.append(100 * abs(e["proposed"] - e["fresh"]) / e["fresh"])
            rows.append(row)
        if not rows:
            continue
        path = PY / "data" / f"2026_1forwarding_case1_{axis}.csv"
        with open(path, "w", newline="") as fh:
            cols = list(dict.fromkeys(k for r in rows for k in r))
            w = csv.DictWriter(fh, fieldnames=cols, restval="nan")
            w.writeheader(); w.writerows(rows)
        print(f"wrote {path} ({len(rows)} points)")
        tag = axis.capitalize()
        for name, _ in METRICS:
            mac[f"caseOne{tag}{name}LeadLo"] = f"{min(leads[name]):.1f}"
            mac[f"caseOne{tag}{name}LeadHi"] = f"{max(leads[name]):.1f}"
            mac[f"caseOne{tag}Mare{name}"] = f"{100 * st.mean(errs[name]):.1f}"
            if leads.get("la" + name):
                mac[f"caseOne{tag}{name}OverLaLo"] = f"{min(leads['la' + name]):.1f}"
                mac[f"caseOne{tag}{name}OverLaHi"] = f"{max(leads['la' + name]):.1f}"
        mac[f"caseOne{tag}EnergyGapMax"] = f"{max(egap):.1f}"
        if fig in PLOTTED:
            allgap += egap
        mac[f"caseOne{tag}Points"] = len(rows)
        mac[f"caseOne{tag}Xmin"] = rows[0][xcol]
        mac[f"caseOne{tag}Xmax"] = rows[-1][xcol]
    for name, _ in METRICS:
        if allerr[name]:
            mac[f"caseOneMare{name}"] = f"{100 * st.mean(allerr[name]):.1f}"
    if allgap:
        mac["caseOneEnergyGapMax"] = f"{max(allgap):.1f}"
    mac["caseOneK"] = FIGURES["case1_energy"]["overrides"](0)["cacheSize"]
    seeds = {len(v) for k, v in runs.items() if k[2] in ARMS}
    mac["caseOneSeeds"] = min(seeds) if seeds else 0
    dst = PY / "results" / "preface-case1.tex"
    with open(dst, "w") as fh:
        fh.write("% fig:case1 (Case 1, infinite Content Store), generated by\n"
                 "% results/paper/make_case1.py. Do not hand-edit.\n")
        for k, v in mac.items():
            fh.write(f"\\newcommand{{\\prefaceN{k}}}{{{v}}}\n")
    print(open(dst).read())


if __name__ == "__main__":
    main()
