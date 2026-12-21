"""Finite Content Store (K < N) at R_D = T_D, one probe per minislot, one common period.

Compares, on the paper's short-retention capacity sweep (figure 'retention_matched': N=100,
C=50, gamma=0.02, Zipf 0.8, T_D=R_D=20, d=0.5, links in [0.5,0.95], K=1..10, LU and CALU, each
point at the lambda its ndnSIM run was calibrated to, on ndnSIM's producer population):

  model    model_phased.py with a common period. Two clocks: 'paper' credits T - t (Eq. rtof on
           the minislot clock); 'new' takes freshness, the probe index and the store's utility at
           ndnSIM's in-slot instants (request 0.2027, probe 0.40, delivery 0.8885 of a minislot).
  P6       Proposition 6 of the paper (preface/caching_chain.py, at B = 1).
  sim      a simulation of the same model (sim.simulate_phased), on ndnSIM's in-slot clock.
  ndnSIM   the campaign's own retention_matched runs (results/paper/caching_runs.csv, common
           period since B5, 20 seeds); issued less the 236 NFD management Interests every run
           counts as CS lookups. ndnsim_aligned.csv (the pre-B5 rerun) is the fallback.

    python3 evaluate.py            # writes results.csv and prints the table (evaluate.log)
    python3 evaluate.py --report   # reprints from results.csv
    python3 evaluate.py --macros   # writes results/preface-cachetd.tex from results.csv
"""
from __future__ import annotations

import csv
import json
import statistics as st
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(REPO / "results" / "paper"))

from model_phased import model                     # noqa: E402
from sim import simulate_phased                    # noqa: E402
from preface.caching_chain import predict          # noqa: E402

FIG = "retention_matched"
KS = list(range(1, 11))
RULES = {"lu": 0, "calu": 1}
PERIODS = 200_000
NS_CLOCK = dict(th_hit=0.2027, th_probe=0.40, th_fetch=0.8885)
MGMT = 236                     # NFD management Interests counted in every run's 'issued'


def setup(fig, K):
    from make_caching_model import world
    f, d, beta, rho = world(fig, K)
    C, gamma, T = f["nConsumers"], f["gamma"], f["tdSlots"]
    q = rho / rho.sum()
    return d, beta, q, C, gamma, T


def run(fig, K, rule, lam, seed, periods=PERIODS):
    d, beta, q, C, gamma, T = setup(fig, K)
    rho = C * gamma * q
    nu = 1 - (1 - gamma * q) ** C
    a = RULES[rule]
    m0 = model(d, beta, rho, nu, T, K, lam, a)
    mn = model(d, beta, rho, nu, T, K, lam, a, None, **NS_CLOCK)
    p6 = predict(d, beta, rho, nu, T, T, K, lam, a)
    sim = simulate_phased(d, beta, q, C, gamma, T, K, lam, a, np.zeros(len(d), int),
                          periods=periods, seed=seed, **NS_CLOCK)
    k0 = model(d, beta, rho, nu, T, 0, lam, a, None, **NS_CLOCK)
    inf = model(d, beta, rho, nu, T, len(d), lam, a, None, **NS_CLOCK)
    return dict(K=K, rule=rule, lam=lam,
                paper_SAT=m0["SAT"], paper_HR=m0["HR"], paper_J=m0["J"],
                new_SAT=mn["SAT"], new_HR=mn["HR"], new_J=mn["J"],
                p6_SAT=p6["SAT"], p6_HR=p6["HR"],
                sim_SAT=sim["SAT"], sim_HR=sim["HR"], sim_J=sim["J"],
                k0_SAT=k0["SAT"], inf_SAT=inf["SAT"], inf_HR=inf["HR"])


def one(job):
    K, rule, lam = job
    return run(FIG, K, rule, lam, seed=K + 50 * RULES[rule])


CAMPAIGN = REPO / "results" / "paper" / "caching_runs.csv"


def ndnsim(path=None):
    ns = defaultdict(list)
    if path is None and CAMPAIGN.exists():
        for r in csv.DictReader(open(CAMPAIGN)):
            if r["rc"] == "0" and r["figure"] == FIG and r["rule"] in RULES:
                ns[(int(r["X"]), r["rule"])].append(r)
    if not ns:
        path = path or HERE / "ndnsim_aligned.csv"
        for r in csv.DictReader(open(path)):
            if r["rc"] == "0":
                ns[(int(r["K"]), r["rule"])].append(r)
    out = {}
    for k, rows in ns.items():
        I = sum(float(r["issued"]) - MGMT for r in rows)
        out[k] = dict(ns_SAT=sum(float(r["served"]) for r in rows) / I,
                      ns_HR=sum(float(r["hits"]) for r in rows) / I,
                      ns_J=sum(float(r["J"]) for r in rows) / I, ns_n=len(rows))
    return out


def main():
    lams = json.loads((REPO / "results" / "paper" / "caching_lambda.json").read_text())["lambdas"]
    jobs = [(K, rule, lams[f"{FIG}:{K}:{rule}"]) for K in KS for rule in RULES]
    with ProcessPoolExecutor(max_workers=20) as pool:
        rows = list(pool.map(one, jobs))
    ns = ndnsim()
    for r in rows:
        r.update(ns.get((r["K"], r["rule"]), {}))
    with open(HERE / "results.csv", "w", newline="") as fh:
        keys = list(dict.fromkeys(k for r in rows for k in r))
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader(); w.writerows(rows)
    report(rows)


def report(rows):
    rows = [{k: (v if k == "rule" else float(v)) for k, v in r.items() if v not in ("", None)} for r in rows]
    ns = all("ns_SAT" in r for r in rows)
    print("one probe per minislot, one common period; new = model on ndnSIM's in-slot clock,"
          " paper = model on the minislot clock")
    print(f"{'K':>2} {'rule':4} | {'SAT new':>7} {'P6':>6} {'sim':>6} {'ndnSIM':>6} | {'HR new':>6} {'P6':>6}"
          f" {'sim':>6} {'ndnSIM':>6} | {'J new':>6} {'sim':>6} {'ndnSIM':>6} {'paper':>6} | K=0 SAT | K=N SAT HR")
    for r in sorted(rows, key=lambda r: (r["K"], r["rule"] != "lu")):
        g = lambda k, f="6.4f": format(r[k], f) if k in r else "   -  "
        print(f"{int(r['K']):>2} {r['rule']:4} | {g('new_SAT', '7.4f')} {g('p6_SAT')} {g('sim_SAT')} {g('ns_SAT')} |"
              f" {g('new_HR')} {g('p6_HR')} {g('sim_HR')} {g('ns_HR')} |"
              f" {g('new_J', '6.3f')} {g('sim_J', '6.3f')} {g('ns_J', '6.3f')} {g('paper_J', '6.3f')} |"
              f" {r['k0_SAT']:.4f} | {r['inf_SAT']:.4f} {r['inf_HR']:.4f}")

    def mare(a, ref, m):
        return 100 * st.mean(abs(r[f"{a}_{m}"] - r[f"{ref}_{m}"]) / r[f"{ref}_{m}"] for r in rows)
    print("\nmean absolute relative error (%):")
    for ref, name in (("sim", "simulation"),) + ((("ns", "ndnSIM"),) if ns else ()):
        print(f"  vs {name:<10}  model: SAT {mare('new', ref, 'SAT'):5.2f} HR {mare('new', ref, 'HR'):5.2f}"
              f" RToF {mare('new', ref, 'J'):5.2f}   Prop. 6: SAT {mare('p6', ref, 'SAT'):5.2f}"
              f" HR {mare('p6', ref, 'HR'):5.2f}")
    if ns:
        print(f"  simulation vs ndnSIM: SAT {mare('sim', 'ns', 'SAT'):5.2f} HR {mare('sim', 'ns', 'HR'):5.2f}"
              f" RToF {mare('sim', 'ns', 'J'):5.2f}")
    by = defaultdict(dict)
    for r in rows: by[int(r["K"])][r["rule"]] = r
    print("  max |CALU - LU|: " + ", ".join(
        f"{m} sim {max(abs(v['calu'][f'sim_{m}'] - v['lu'][f'sim_{m}']) for v in by.values()):.4f}"
        f" model {max(abs(v['calu'][f'new_{m}'] - v['lu'][f'new_{m}']) for v in by.values()):.4f}"
        for m in ("SAT", "HR")))


def relax_gap(rows):
    """What relaxing the one-transmission radio costs in Case 1 (K >= N): mean over the sweep's
    points, each at its own lambda, of Proposition 5's SAT (radio relaxed) over the one-radio
    forward pass of Proposition 6(c), in percent. Both on the minislot clock."""
    from closed_form import closed_form, closed_form_b1
    out = []
    for r in rows:
        d, beta, q, C, gamma, T = setup(FIG, int(r["K"]))
        rho, nu = C * gamma * q, 1 - (1 - gamma * q) ** C
        a, N = RULES[r["rule"]], len(d)
        out.append(closed_form(d, beta, rho, nu, T, N, r["lam"], a)["SAT"]
                   / closed_form_b1(d, beta, rho, nu, T, N, r["lam"], a)["SAT"] - 1)
    return 100 * st.mean(out)


def raw_mare(rows):
    """MARE against ndnSIM with the MGMT management Interests left in 'issued'. Each ndnSIM
    metric is a ratio of sums over its runs, so leaving them in scales it by I/(I + n MGMT),
    with I the issued requests net of them, summed over the point's n runs."""
    net = defaultdict(float)
    nrun = defaultdict(int)
    for r in csv.DictReader(open(CAMPAIGN)):
        if r["rc"] == "0" and r["figure"] == FIG and r["rule"] in RULES:
            net[(int(r["X"]), r["rule"])] += float(r["issued"]) - MGMT
            nrun[(int(r["X"]), r["rule"])] += 1
    raw = []
    for r in rows:
        k = (int(r["K"]), r["rule"])
        f = net[k] / (net[k] + nrun[k] * MGMT)
        raw.append({**r, **{f"raw_{m}": r[f"ns_{m}"] * f for m in ("SAT", "HR", "J")}})
    return {f"MareNoMgmt{m.replace('J', 'RToF')}": f"{mare_rows(raw, 'new', 'raw', m):.1f}"
            for m in ("SAT", "HR", "J")} | {
            "MgmtBias": f"{100 * st.mean(1 - net[k] / (net[k] + nrun[k] * MGMT) for k in net):.1f}"}


def mare_rows(rows, a, ref, m):
    return 100 * st.mean(abs(r[f"{a}_{m}"] - r[f"{ref}_{m}"]) / r[f"{ref}_{m}"] for r in rows)


def macros(rows, path=REPO / "python_code" / "2026_Forwarding" / "results" / "preface-cachetd.tex"):
    """LaTeX macros for PreFACE.tex (Proposition prop:retention-td, Section res-model)."""
    rows = [{k: (v if k == "rule" else float(v)) for k, v in r.items() if v not in ("", None)} for r in rows]

    def mare(a, ref, m):
        return 100 * st.mean(abs(r[f"{a}_{m}"] - r[f"{ref}_{m}"]) / r[f"{ref}_{m}"] for r in rows)
    by = defaultdict(dict)
    for r in rows: by[int(r["K"])][r["rule"]] = r
    gap = max(abs(v["calu"][f"{s}_{m}"] - v["lu"][f"{s}_{m}"]) for v in by.values() for m in ("SAT", "HR") for s in ("ns", "sim", "new"))
    m = {"Points": len(rows), "Seeds": int(min(r["ns_n"] for r in rows)), "Kmax": int(max(r["K"] for r in rows)),
         "Mgmt": MGMT,
         "MareSAT": f"{mare('new', 'ns', 'SAT'):.1f}", "MareHR": f"{mare('new', 'ns', 'HR'):.1f}",
         "MareRToF": f"{mare('new', 'ns', 'J'):.1f}",
         "PsixMareSAT": f"{mare('p6', 'ns', 'SAT'):.1f}", "PsixMareHR": f"{mare('p6', 'ns', 'HR'):.1f}",
         "SimMareSAT": f"{mare('sim', 'ns', 'SAT'):.1f}", "SimMareHR": f"{mare('sim', 'ns', 'HR'):.1f}",
         "SimMareRToF": f"{mare('sim', 'ns', 'J'):.1f}",
         "PaperClockRToF": f"{100 * st.mean(r['paper_J'] / r['new_J'] - 1 for r in rows):.0f}",
         # the two adjustments of Section res-model, undone one at a time: the error on the
         # minislot clock of eq:rtof, and the error with the management Interests left in
         "MareRToFPaperClock": f"{mare('paper', 'ns', 'J'):.1f}",
         **raw_mare(rows),
         "CaluGap": f"{max(np.ceil(gap * 1000) / 1000, 0.001):.3f}",
         "RelaxGapSAT": f"{relax_gap(rows):.0f}"}
    with open(path, "w") as fh:
        fh.write("% Accuracy of Proposition prop:retention-td (R_D = T_D, K < N), generated by\n"
                 "% python_code/2026_Forwarding/analysis_finite_cs/evaluate.py --macros. Do not hand-edit.\n")
        for k, v in m.items():
            fh.write(f"\\newcommand{{\\prefaceNtd{k}}}{{{v}}}\n")
    print(open(path).read())


if __name__ == "__main__":
    if "--macros" in sys.argv:
        macros(list(csv.DictReader(open(HERE / "results.csv"))))
    elif "--report" in sys.argv:
        report(list(csv.DictReader(open(HERE / "results.csv"))))
    else:
        main()
        macros(list(csv.DictReader(open(HERE / "results.csv"))))
