"""fig:retention, tab:cachegrid and their macros, from run_caching_tdgrid.py's fig and calu grids.

Every point keeps copies until the period ends (T_L = T_D) on the wide channel. fig:retention
sweeps one axis at a time through wide / T_D=2000 / C=3 / z=0.8: the period T_D, the capacity C,
the link ceiling and the skew z. tab:cachegrid is the calu grid (T_D x C x z around that point).
Metrics are per issued request, less the NFD management Interests every run counts; J is
divided by T_D, so the T_D row can share one axis.

Writes data/2026_1cachefig_<row>.csv, data/2026_1cachefig_model_<row>.csv (Proposition
prop:retention-td(a)'s LU and CALU lines) and results/preface-cachefig.tex. The model is solved once
and cached in results/paper/cachefig_model.csv; --model re-solves it.

    PREFACE_BIN=... python3 make_cachefig.py [--model]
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

from harness import OUT, REPO, binary
import run_caching_tdgrid as g

PY = REPO / "python_code" / "2026_Forwarding"
RULES = ["lru", "lfu", "cfpc", "pfc", "lu", "calu"]
RIVALS = ["cfpc", "pfc", "lru", "lfu"]
METRICS = ["SAT", "HR", "J"]
ROWS = {  # row -> (x column, x of a point)
    "td": ("X_TD", lambda p: p[1]),
    "cap": ("X_cache_capacity", lambda p: p[2]),
    "link": ("X_link_high", lambda p: g.CHANNELS[p[0]]["linkHigh"]),
    "skew": ("X_skew", lambda p: p[3]),
}
ROWNAME = {"td": "Td", "cap": "Cap", "link": "Link", "skew": "Skew"}
MODEL_CSV = OUT / "cachefig_model.csv"
# --tie: fig:retention redrawn with the top fraction run_tie.FIG_F of items tied in popularity
# (run_tie.py --set fig), plus a fifth row over the tie fraction f at the centre; tab:cachegrid
# stays the plain-Zipf calu grid. Points are then (channel, T_D, C, z, f).
TIE = "--tie" in sys.argv
if TIE:
    import run_tie as rt          # patches g.flags to take the tie fraction as pt[4]
    # fig:retention keeps the capacity, link and skew rows only (the T_D and f rows were cut)
    ROWS.pop("td")
    MODEL_CSV = OUT / "tiefig_model.csv"
MGMT = 236                      # NFD management Interests counted in every run's issued
# ndnSIM's in-slot instants of a request, a probe and a delivery (analysis_finite_cs/evaluate.py)
NS_CLOCK = dict(th_hit=0.2027, th_probe=0.40, th_fetch=0.8885)


def load(name):
    by = defaultdict(dict)
    for r in csv.DictReader(open(OUT / f"caching_tdgrid_{name}_runs.csv")):
        if r["rc"] != "0":
            continue
        pt = (r["channel"], int(r["TD"]), int(r["C"]), float(r["z"]))
        iss = float(r["issued"]) - MGMT   # NFD management Interests are not requests
        by[(pt, r["rule"])][r["seed"]] = dict(
            SAT=float(r["served"]) / iss, HR=float(r["hits"]) / iss,
            J=float(r["J"]) / iss / pt[1], E=float(r["mean_energy_per_slot"]))
    return by


def load_tie():
    """tie_runs.csv, and the plain-Zipf centre (f=0) and uniform (f=1, identical runs) points of the
    fig grid, keyed by (channel, T_D, C, z, f)."""
    by = defaultdict(dict)

    def add(pt, r):
        iss = float(r["issued"]) - MGMT
        by[(pt, r["rule"])][r["seed"]] = dict(
            SAT=float(r["served"]) / iss, HR=float(r["hits"]) / iss,
            J=float(r["J"]) / iss / pt[1], E=float(r["mean_energy_per_slot"]))
    for r in csv.DictReader(open(OUT / "tie_runs.csv")):
        if r["rc"] == "0":
            add((r["channel"], int(r["TD"]), int(r["C"]), float(r["z"]), float(r["f"])), r)
    c = g.FIG_CENTRE
    for r in csv.DictReader(open(OUT / "caching_tdgrid_fig_runs.csv")):
        if r["rc"] == "0" and (r["channel"], int(r["TD"]), int(r["C"])) == c[:3]:
            if float(r["z"]) == c[3]:
                add(c + (0.0,), r)
            elif float(r["z"]) == 0.0:
                add(c + (1.0,), r)
    return by


def mean(by, pt, rule, k):
    return st.mean(m[k] for m in by[(pt, rule)].values())


def sem(by, pt, rule, k):
    v = [m[k] for m in by[(pt, rule)].values()]
    return st.stdev(v) / math.sqrt(len(v))


def paired(by, pt, a, b, k):
    """Seed-paired difference of a over b, % of b's mean: (mean, standard error)."""
    A, B = by[(pt, a)], by[(pt, b)]
    s = sorted(set(A) & set(B))
    d = [A[i][k] - B[i][k] for i in s]
    ref = st.mean(B[i][k] for i in s)
    return 100 * st.mean(d) / ref, 100 * st.stdev(d) / math.sqrt(len(d)) / ref


def best_rival(by, pt, k):
    return max(RIVALS, key=lambda r: mean(by, pt, r, k))


def fmt(v, nd=1):
    return f"{v:.{nd}f}"


def signed(v, nd=1):
    """For use inside math mode, where a hyphen is already a minus sign."""
    return f"{v:+.{nd}f}"


# ----------------------------------------------------------------------------- the model
def _world(pt, lam):
    f = g.flags(pt, "lu", lam, 1, 2)
    import numpy as np
    with tempfile.TemporaryDirectory() as d:
        log = Path(d) / "h.log"
        f.update(probeLogFile=log)
        subprocess.run([str(binary())] + [f"--{k}={v}" for k, v in f.items()],
                       capture_output=True, check=True)
        H = np.array([[float(v) for v in l.split()[1:]] for l in open(log) if l.startswith("H ")])
    return f, H[:, 1], H[:, 2], H[:, 3]


def _solve(job):
    """Proposition prop:retention-td(a): one forward pass over the period, the radio shared."""
    sys.path.insert(0, str(PY / "analysis_finite_cs"))
    from model_phased import model as forward_pass
    pt, rule, lam = job
    f, d, beta, rho = _world(pt, lam)
    q = rho / rho.sum()
    R = f["nConsumers"] * f["gamma"] * q
    nu = 1 - (1 - f["gamma"] * q) ** f["nConsumers"]
    p = forward_pass(d, beta, R, nu, pt[1], pt[2], lam, {"lu": 0, "calu": 1}[rule], None,
                     **NS_CLOCK)
    return pt, rule, p["SAT"], p["HR"], p["J"] / pt[1]


def lambdas():
    """Each (point, rule)'s price: rematch_tdgrid.py's where it re-matched, else the original."""
    state = json.loads((OUT / "caching_tdgrid_lambda.json").read_text())
    lams = {**state["lambdas"], **state.get("rematched", {})}
    if TIE:
        c = g.FIG_CENTRE
        tie = json.loads((OUT / "tie_lambda.json").read_text())["lambdas"]
        for r in RULES:     # the f=0 and f=1 ends of the tie row are fig-grid runs
            tie.setdefault(f"{g.key(c + (0.0,))}:{r}", lams[f"{g.key(c)}:{r}"])
            tie.setdefault(f"{g.key(c + (1.0,))}:{r}", lams[f"{g.key(c[:3] + (0.0,))}:{r}"])
        return tie
    return lams


def model(pts, resolve):
    """Solved at each run's own lambda; a cached solution is reused only at the same lambda."""
    lams = lambdas()
    want = {(pt, r): lams[f"{g.key(pt)}:{r}"] for pt in pts for r in ("lu", "calu")}
    rows = {}
    if MODEL_CSV.exists() and not resolve:
        for r in csv.DictReader(open(MODEL_CSV)):
            pt = (r["channel"], int(r["TD"]), int(r["C"]), float(r["z"]))
            if TIE:
                pt = pt + (float(r["f"]),)
            if (pt, r["rule"]) in want and "lam" in r and abs(float(r["lam"]) - want[(pt, r["rule"])]) < 1e-9:
                rows[(pt, r["rule"])] = r
    jobs = [(pt, r, lam) for (pt, r), lam in want.items() if (pt, r) not in rows]
    if jobs:
        with ProcessPoolExecutor(max_workers=24) as pool:
            for pt, r, sat, hr, j in pool.map(_solve, jobs):
                rows[(pt, r)] = dict(channel=pt[0], TD=pt[1], C=pt[2], z=pt[3], rule=r,
                                     lam=repr(want[(pt, r)]), SAT=sat, HR=hr, J=j)
                if TIE:
                    rows[(pt, r)]["f"] = pt[4]
                print(f"  model {g.key(pt)} {r}: SAT={sat:.4f} HR={hr:.4f} J={j:.4f}",
                      flush=True)
        with open(MODEL_CSV, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["channel", "TD", "C", "z"] + (["f"] if TIE else [])
                               + ["rule", "lam", "SAT", "HR", "J"])
            w.writeheader()
            w.writerows(rows.values())
    return {k: (float(v["SAT"]), float(v["HR"]), float(v["J"])) for k, v in rows.items()}


# ----------------------------------------------------------------------------- outputs
def main():
    fig, grid = (load_tie() if TIE else load("fig")), load("calu")
    if TIE:
        rows = {r: [p + (rt.FIG_F,) for p in g.FIG_ROWS[r]] for r in ROWS}
    else:
        rows = {r: g.FIG_ROWS[r] for r in ROWS}
    pts = sorted({p for ps in rows.values() for p in ps}, key=str)
    missing = [g.key(p) for p in pts for r in RULES if len(fig[(p, r)]) < 20]
    if missing:
        sys.exit(f"incomplete points: {missing}")
    mod = model(pts, "--model" in sys.argv)

    for row, (xcol, xof) in ROWS.items():
        ps = sorted(rows[row], key=xof)
        header = [xcol] + [f"Y_{r}_{k}{s}" for r in RULES for k in METRICS for s in ("", "_error")]
        with open(PY / "data" / f"2026_1cachefig_{row}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            for p in ps:
                w.writerow([xof(p)] + [f"{v:.6g}" for r in RULES for k in METRICS
                                       for v in (mean(fig, p, r, k), sem(fig, p, r, k))])
        with open(PY / "data" / f"2026_1cachefig_model_{row}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow([xcol] + [f"Y{k}_{r}" for r in ("lu", "calu") for k in METRICS])
            for p in ps:
                w.writerow([xof(p)] + [f"{mod[(p, r)][i]:.6g}" for r in ("lu", "calu")
                                       for i in (0, 1, 2)])

    mac = ["% fig:retention and tab:cachegrid (Case 2 at T_L = T_D), generated by",
           "% results/paper/make_cachefig.py. Do not hand-edit: rerun the generator."]

    def M(name, v):
        mac.append(f"\\newcommand{{\\prefaceNcf{name}}}{{{v}}}")

    c = g.FIG_CENTRE + ((rt.FIG_F,) if TIE else ())
    if TIE:
        M("TieF", rt.FIG_F)
        M("TieFmin", min(rt.FS)); M("TieFmax", max(rt.FS))
    M("TD", c[1]); M("C", c[2]); M("Z", c[3]); M("Seeds", 20)
    M("LinkLow", g.CHANNELS["wide"]["linkLow"]); M("LinkHigh", g.CHANNELS["wide"]["linkHigh"])
    if "td" in rows:
        M("TDmin", min(p[1] for p in rows["td"])); M("TDmax", max(p[1] for p in rows["td"]))

    # CALU (= LU, below) against the best of the four rivals, per row and over all points
    allres = []
    for row in ROWS:
        for k in METRICS:
            gs = [paired(fig, p, "calu", best_rival(fig, p, k), k) for p in rows[row]]
            M(f"{ROWNAME[row]}Best{k}Lo", fmt(min(x[0] for x in gs)))
            M(f"{ROWNAME[row]}Best{k}Hi", fmt(max(x[0] for x in gs)))
    for p in pts:
        allres.append(all(paired(fig, p, "calu", best_rival(fig, p, k), k)[0]
                          - 2 * paired(fig, p, "calu", best_rival(fig, p, k), k)[1] > 0
                          for k in METRICS))
    M("Points", len(pts)); M("BestResolved", sum(allres))
    # the T_D row's two ends: the period is what the retention rules exploit
    td = sorted(rows.get("td", []), key=lambda p: p[1])
    for tag, p in ((("TdLow", td[0]), ("TdHigh", td[-1])) if td else ()):
        for k in METRICS:
            M(f"{tag}Best{k}", fmt(paired(fig, p, "calu", best_rival(fig, p, k), k)[0]))
    for k in METRICS:
        M(f"CentreBest{k}", fmt(paired(fig, c, "calu", best_rival(fig, c, k), k)[0]))
        M(f"CentreBest{k}Se", fmt(paired(fig, c, "calu", best_rival(fig, c, k), k)[1]))
    for r in ("cfpc", "pfc"):
        M(f"CaluOver{r.capitalize()}Hi",
          fmt(max(paired(fig, p, "calu", r, "SAT")[0] for p in pts)))
    rivals_named = {best_rival(fig, p, k) for p in pts for k in METRICS}
    M("BestRivals", ", ".join(sorted(x.upper() for x in rivals_named)))

    # CALU against LU over the figure's and the grid's points, and how its gaps track energy
    # (in --tie mode this plain-Zipf summary still comes from the plain figure and the grid)
    pfig, ppts = (load("fig"), sorted({p for ps in g.FIG_ROWS.values() for p in ps}, key=str)) \
        if TIE else (fig, pts)
    both = [(pfig, p) for p in ppts] + [(grid, p) for p in sorted({p for p, _ in grid}, key=str)
                                         if p not in ppts]
    # uniform popularity (z=0) is reported on its own: every d_c ties, so LU's utility cannot
    # separate the copies and CALU's 1/ell_n decides; the summary below is over z > 0
    for b, p in both:
        if p[3] == 0.0:
            for k in METRICS + ["E"]:
                m_, se_ = paired(b, p, "calu", "lu", k)
                M(f"Uniform{k}", fmt(m_))
                M(f"Uniform{k}Abs", fmt(abs(m_)))
                M(f"Uniform{k}Sigma", f"{abs(m_) / se_:.0f}")
    both = [(b, p) for b, p in both if p[3] != 0.0]
    gaps = [(paired(b, p, "calu", "lu", "SAT"), paired(b, p, "calu", "lu", "E"),
             [paired(b, p, "calu", "lu", k) for k in METRICS]) for b, p in both]
    M("LuPoints", len(gaps))
    M("LuSATMax", fmt(max(abs(x[0][0]) for x in gaps)))
    M("LuEMax", fmt(max(abs(x[1][0]) for x in gaps)))
    M("LuAllResolved", sum(all(m[0] - 2 * m[1] > 0 for m in x[2]) for x in gaps))
    M("LuAnyResolvedNeg", sum(any(m[0] + 2 * m[1] < 0 for m in x[2]) for x in gaps))
    xs, ys = [x[1][0] for x in gaps], [x[0][0] for x in gaps]
    import numpy as np
    M("LuECorr", f"{np.corrcoef(xs, ys)[0, 1]:.2f}")
    if TIE:
        # CALU over LU with the top items tied: the four rows at FIG_F, and the tie row
        four = sorted({p for r_ in ROWS if r_ != "tie" for p in rows[r_]}, key=str)
        tg = {p: {k: paired(fig, p, "calu", "lu", k) for k in METRICS + ["E"]} for p in four}
        for k in METRICS + ["E"]:
            M(f"TieLu{k}Lo", fmt(min(v[k][0] for v in tg.values())))
            M(f"TieLu{k}Hi", fmt(max(v[k][0] for v in tg.values())))
        M("TieLuHRAbsMax", fmt(max(abs(v["HR"][0]) for v in tg.values())))
        M("TieLuPoints", len(four))
        M("TieLuResolved", sum(v["SAT"][0] - 2 * v["SAT"][1] > 0 and v["J"][0] - 2 * v["J"][1] > 0
                               for v in tg.values()))
        M("TieLuNegResolved", sum(v["SAT"][0] + 2 * v["SAT"][1] < 0 for v in tg.values()))
        M("TieLuEOver", sum(v["E"][0] > 0 for v in tg.values()))
        for k in ("SAT", "J", "E"):
            M(f"TieCentreLu{k}", fmt(tg[c][k][0]))
            M(f"TieCentreLu{k}Sigma", f"{abs(tg[c][k][0]) / tg[c][k][1]:.0f}")
        # the low-T_D end: retention matters little when a period is short
        if "td" in rows:
            td_ = sorted(rows["td"], key=lambda p: p[1])
            M("TieTdLowLuSAT", fmt(tg[td_[0]]["SAT"][0]))
        if "tie" in rows:
            tr = {p[4]: paired(fig, p, "calu", "lu", "SAT")[0] for p in rows["tie"]}
            best_f = max(tr, key=tr.get)
            M("TieRowBestF", best_f); M("TieRowBestSAT", fmt(tr[best_f]))
            M("TieRowZeroSAT", fmt(tr[0.0]))
            M("TieRowOneSAT", fmt(tr[1.0]))

    # the energy-matching tolerance across all six rules at the figure's points
    egap = max(100 * abs(mean(fig, p, r, "E") - mean(fig, p, "lu", "E")) / mean(fig, p, "lu", "E")
               for p in pts for r in RULES)
    M("EnergyGapMax", fmt(egap))

    # Proposition prop:retention against ndnSIM on the LU and CALU points of the figure
    # with ties, the model breaks LU's ties by index and ndnSIM by arrival: only CALU is compared
    mrules = ("calu",) if TIE else ("lu", "calu")

    def mare(ps, i, k):
        return 100 * st.mean(abs(mod[(p, r)][i] - mean(fig, p, r, k)) / mean(fig, p, r, k)
                             for p in ps for r in mrules)
    M("ModelPoints", len(mrules) * len(pts))
    M("MareSAT", fmt(mare(pts, 0, "SAT"))); M("MareHR", fmt(mare(pts, 1, "HR")))
    M("MareJ", fmt(mare(pts, 2, "J")))
    for row in ROWS:
        M(f"MareHR{ROWNAME[row]}", fmt(mare(rows[row], 1, "HR")))
    M("ModelLuCaluMax", fmt(max(100 * abs(mod[(p, "calu")][1] - mod[(p, "lu")][1])
                                / mod[(p, "lu")][1] for p in pts)))

    # tab:cachegrid: the calu grid, one row per (T_D, C, z); with --tie, the same cells at the tie
    if TIE:
        gp = set(rt.GRID_POINTS)
        grid = {k: v for k, v in fig.items() if k[0] in gp}
        miss = [g.key(p) for p in gp for r in RULES if len(grid.get((p, r), {})) < 20]
        if miss:
            sys.exit(f"incomplete tie grid points: {miss}")
    body = []
    for p in sorted({p for p, _ in grid}, key=lambda p: (p[1], p[2], p[3])):
        cells = []
        for k in ("SAT", "HR"):
            m_, s_ = paired(grid, p, "calu", best_rival(grid, p, k), k)
            cells.append(f"${signed(m_)}$ ({fmt(abs(m_) / s_, 0) if s_ else '--'})")
        m_, s_ = paired(grid, p, "calu", "lu", "SAT")
        e_, _ = paired(grid, p, "calu", "lu", "E")
        cells += [f"${signed(m_)}$ ({fmt(abs(m_) / s_, 0)})", f"${signed(e_)}$"]
        star = "$\\star$" if p == c else ""
        body.append(f"{p[1]}{star} & {p[2]} & {p[3]} & " + " & ".join(cells) + " \\\\")
    mac.append("\\newcommand{\\prefaceCfGridRows}{%\n" + "\n".join(body) + "}")
    M("GridSeeds", 20); M("GridCells", len(body))

    out = PY / "results" / "preface-cachefig.tex"
    out.write_text("\n".join(mac) + "\n")
    print("\n".join(mac))
    print("next: (cd python_code/2026_Forwarding && python3 tools/inline_data.py)")


if __name__ == "__main__":
    main()
