"""Generate results/preface-stopping.tex: Section V's stopping index, checked per producer.

Reads the event logs run_stopping.py writes (stopping/*.log) and compares, producer by
producer, what the forwarder did in each duty-cycle period with the closed forms of
stopping_lib.py. Do not hand-edit the output: rerun this.

A period is scored only if its first probe left room for the whole predicted allowance
before the period ended, since a period entered late is cut by the boundary and not by the
price. The measured index of a producer is the most frequent identification-probe count over
its scored periods that drew no reply: in those the allowance is spent in full, so the count
is the allowance itself.
"""
from __future__ import annotations

import csv, math, statistics as st
from collections import Counter, defaultdict
from pathlib import Path

from stopping_lib import (e_failures_served, e_probes, m_exact, m_frozen, p_serve, read_log)

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
LOGS = HERE / "stopping"
RUNS = HERE / "stopping_runs.csv"
OUT = REPO / "python_code" / "2026_Forwarding" / "results" / "preface-stopping.tex"
TD = 40
MIN_PERIODS = 30          # per producer and seed, before its rates are compared


def score(path, lam):
    """Per-producer comparison rows for one run."""
    hdr, per, _ = read_log(path, TD)
    rows = []
    for i, h in sorted(hdr.items()):
        d, n, rho = h["d"], h["n"], h["rho"]
        m0, mx = m_frozen(d, n, rho, lam, TD), m_exact(d, n, rho, lam, TD)
        probed = any(j == i for (j, _k) in per)
        ps = [r for (j, _k), r in per.items()
              if j == i and r["first"] is not None and r["first"] <= TD - max(m0, 1) - 1]
        dry = [r["x"] for r in ps if not r["ok"]]
        wet = [r["x"] - 1 for r in ps if r["ok"]]
        rows.append(dict(i=i, d=d, n=n, rho=rho, m0=m0, mx=mx, probed=probed, nper=len(ps),
                         mode=Counter(dry).most_common(1)[0][0] if dry else None,
                         dry_hit=sum(1 for x in dry if x == m0), dry_n=len(dry),
                         ps=(sum(r["ok"] for r in ps) / len(ps)) if ps else None,
                         ex=st.mean([r["x"] for r in ps]) if ps else None,
                         fail=st.mean(wet) if wet else None))
    return rows


def mare(pairs):
    v = [abs(a - b) / b for a, b in pairs if b]
    return 100.0 * st.mean(v) if v else float("nan")


def main():
    runs = [r for r in csv.DictReader(open(RUNS)) if r["rc"] == "0"]
    macros = {}
    put = lambda k, v, f="{:.1f}": macros.__setitem__("prefaceNstop" + k,
                                                      f.format(v) if isinstance(v, float) else str(v))
    by = defaultdict(list)
    for r in runs:
        by[(r["arm"], float(r["lam"]), r["link"])].extend(
            [dict(x, seed=r["seed"]) for x in score(LOGS / r["log"], float(r["lam"]))])

    # --- the price arm: the nominal population at three prices -------------------------
    tags = {1.6571: "Lo", 3.3142: "Nom", 6.6284: "Hi"}
    allrows = []
    for lam, tag in tags.items():
        rs = by[("price", lam, "")]
        act = [x for x in rs if x["m0"] >= 1 and x["nper"] >= MIN_PERIODS and x["mode"] is not None]
        allrows += act
        seeds = len({x["seed"] for x in rs})
        put(f"Active{tag}Pred", round(sum(1 for x in rs if x["m0"] >= 1) / seeds), "{}")
        put(f"Active{tag}Meas", round(sum(1 for x in rs if x["probed"]) / seeds), "{}")
        put(f"Index{tag}Pred", st.mean(x["m0"] for x in act), "{:.2f}")
        put(f"Index{tag}Meas", st.mean(x["mode"] for x in act), "{:.2f}")
        put(f"Agree{tag}", 100.0 * sum(1 for x in act if x["mode"] == x["m0"]) / len(act))
        put(f"Lam{tag}", lam, "{:.2f}")
        # a producer the bar admits that the forwarder never probes sits on the bar itself:
        # its first probe is taken a fraction of a slot into the window, at a residual just
        # under R_D. Report how close the closest such producer is.
        edge = [(x["d"] - lam / (x["rho"] * x["n"] * TD)) / (lam / (x["rho"] * x["n"] * TD))
                for x in rs if x["m0"] >= 1 and not x["probed"]]
        if edge:
            put(f"Edge{tag}", 100.0 * max(edge), "{:.1f}")
    # --- the link arm: one link quality for every producer ------------------------------
    for link, tag in (("0.3", "Three"), ("0.5", "Five"), ("0.7", "Seven"), ("0.9", "Nine")):
        rs = by[("link", 3.3142, link)]
        head = [x for x in rs if x["i"] == 1 and x["mode"] is not None]
        if head:
            put(f"Head{tag}Pred", head[0]["m0"], "{}")
            put(f"Head{tag}Meas", st.mean(x["mode"] for x in head), "{:g}")
            put(f"Head{tag}Agree", sum(1 for x in head if x["mode"] == x["m0"]), "{}")
        act = [x for x in rs if x["m0"] >= 1 and x["nper"] >= MIN_PERIODS and x["mode"] is not None]
        allrows += act
        if act:
            put(f"Link{tag}Pred", st.mean(x["m0"] for x in act), "{:.2f}")
            put(f"Link{tag}Meas", st.mean(x["mode"] for x in act), "{:.2f}")

    put("Lambdas", len(tags), "{}")
    put("Seeds", len({r["seed"] for r in runs}), "{}")
    put("Pairs", len(allrows), "{}")
    put("Agree", 100.0 * sum(1 for x in allrows if x["mode"] == x["m0"]) / len(allrows))
    put("AgreeExact", 100.0 * sum(1 for x in allrows if x["mode"] == x["mx"]) / len(allrows))
    put("AgreeEither", 100.0 * sum(1 for x in allrows if x["mode"] in (x["m0"], x["mx"]))
        / len(allrows))
    put("WithinOne", 100.0 * sum(1 for x in allrows if abs(x["mode"] - x["m0"]) <= 1)
        / len(allrows))
    put("DryAgree", 100.0 * sum(x["dry_hit"] for x in allrows) / sum(x["dry_n"] for x in allrows))
    macros["prefaceNstopPeriods"] = f"{sum(x['nper'] for x in allrows):,}".replace(",", "\\,")
    put("PsMare", mare([(x["ps"], p_serve(x["m0"], x["d"], x["n"])) for x in allrows]))
    put("ExMare", mare([(x["ex"], e_probes(x["m0"], x["d"], x["n"])) for x in allrows]))
    fl = [(x["fail"], e_failures_served(x["m0"], x["n"])) for x in allrows if x["fail"] is not None]
    put("FailMeas", st.mean(a for a, _ in fl), "{:.3f}")
    put("FailPred", st.mean(b for _, b in fl), "{:.3f}")


    # --- system level: freshness per *served* request across the price sweep ---------------
    # The per-fetch result does not carry over to served requests, which include cache hits on
    # older copies; fig:curves' price sweep is where that is measured.
    cr = defaultdict(list)
    for r in csv.DictReader(open(HERE / "curves_runs.csv")):
        if r["rc"] == "0" and r["arm"] in ("pacer", "preface") and float(r["served"]):
            cr[float(r["X"])].append(float(r["J"]) / float(r["served"]))
    lo, hi = min(cr), max(cr)
    put("SysLamLo", lo, "{:.2f}")
    put("SysLamHi", hi, "{:.1f}")
    put("SysFreshLo", st.mean(cr[lo]))
    put("SysFreshHi", st.mean(cr[hi]))

    out = ["% Stopping-index validation, generated by results/paper/make_stopping_numbers.py.",
           "% Do not hand-edit: rerun the generator. Source: stopping/*.log, stopping_runs.csv.",
           f"% {len(runs)} runs, oracle parameters, the forwarding suite's configuration.", ""]
    out += [f"\\newcommand{{\\{k}}}{{{macros[k]}}}" for k in sorted(macros)]
    OUT.write_text("\n".join(out) + "\n")
    print(f"wrote {OUT} ({len(macros)} macros)")
    for k in sorted(macros):
        print(f"  {k} = {macros[k]}")


if __name__ == "__main__":
    main()
