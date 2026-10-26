"""Generate results/preface-learned.tex: Section X-K at packet level.

Reads learned/learned_runs.csv, written by run_learned.py. Do not hand-edit the output:
rerun this.

The error quoted is over traffic seeds on one producer population, which is the weaker
denominator -- Section X-B's point is that a seed-level interval understates how much a
result moves across populations. A comparison already unresolved at seed level is therefore
unresolved a fortiori, which is the direction these numbers run.
"""
from __future__ import annotations

import csv
import statistics as st
from collections import defaultdict

from harness import OUT

SRC = OUT / "learned" / "learned_runs.csv"
DST = OUT.parent.parent / "python_code" / "2026_Forwarding" / "results" / "preface-learned.tex"

TAGS = {"oracle": "Oracle", "estimated": "Est", "estimated_explore": "Exp",
        "estimated_dual": "Dual", "estimated_floor": "Floor",
        "estimated_floor_quarter": "FloorQuarter",
        "estimated_floor_half": "FloorHalf",
        "estimated_floor_threequarter": "FloorThreeQuarter"}

# The coverage-weight frontier, in sweep order. w = 0 is the online-price row: no coverage
# term at all, which is why estimated_dual is its left endpoint rather than a separate run.
WEIGHTS = [("Dual", "0"), ("FloorQuarter", "0.25"), ("FloorHalf", "0.5"),
           ("FloorThreeQuarter", "0.75"), ("Floor", "1")]


def main():
    by = defaultdict(list)
    bad = 0
    for r in csv.DictReader(open(SRC)):
        (by[(r["config"], r["arm"])] if r["rc"] == "0" else []).append(r)
        bad += r["rc"] != "0"

    def ms(rows, key):
        v = [float(x[key]) for x in rows if x.get(key) not in (None, "", "nan")]
        if not v:
            return float("nan"), 0.0
        return st.mean(v), (st.stdev(v) / len(v) ** 0.5 if len(v) > 1 else 0.0)

    m = {}
    m["prefaceNlearnRuns"] = str(sum(len(v) for v in by.values()))
    m["prefaceNlearnFailed"] = str(bad)
    m["prefaceNlearnSeeds"] = str(len(by[("oracle", "proposed")]))

    for cfg, tag in TAGS.items():
        p, f = by.get((cfg, "proposed"), []), by.get((cfg, "fresh"), [])
        if not p or not f:
            continue
        ps, pe = ms(p, "SAT")
        fs, fe = ms(f, "SAT")
        m[f"prefaceNlearn{tag}PaSAT"] = f"{ps:.3f}"
        m[f"prefaceNlearn{tag}FrSAT"] = f"{fs:.3f}"
        m[f"prefaceNlearn{tag}Rel"] = f"{100 * (ps / fs - 1):+.1f}"
        denom = (pe ** 2 + fe ** 2) ** 0.5
        m[f"prefaceNlearn{tag}Sigma"] = f"{(ps - fs) / denom:+.1f}" if denom else "n/a"
        m[f"prefaceNlearn{tag}PaE"] = f"{ms(p, 'mean_energy_per_slot')[0]:.2f}"
        m[f"prefaceNlearn{tag}FrE"] = f"{ms(f, 'mean_energy_per_slot')[0]:.2f}"
        m[f"prefaceNlearn{tag}PaHR"] = f"{ms(p, 'HR')[0]:.3f}"
        m[f"prefaceNlearn{tag}FrHR"] = f"{ms(f, 'HR')[0]:.3f}"

    # HR and J for EVERY configuration, not just the floor rows: Section X-G's table reports
    # all three metrics per row, so a reader sees the trade in one line instead of
    # reconstructing it from prose spread over two pages.
    #
    # A naming trap worth stating once. The runs.csv column "RToF" is already delivered
    # freshness per ISSUED request -- it equals J_total/issued -- so it is the paper's J,
    # the quantity (8a) maximizes. Freshness per SERVED request is J_total/served, computed
    # separately below. The column name is the misleading one; the paper's J is this.
    def per_served(rows):
        return [float(x["J"]) / float(x["served"]) for x in rows if float(x["served"]) > 0]

    def agg(v):
        return (st.mean(v), st.stdev(v) / len(v) ** 0.5 if len(v) > 1 else 0.0) if v else (
            float("nan"), 0.0)

    for cfg, tag in TAGS.items():
        p_, f_ = by.get((cfg, "proposed"), []), by.get((cfg, "fresh"), [])
        if not p_ or not f_:
            continue
        for key, kt in (("HR", "HR"), ("RToF", "J")):
            ph, phe = ms(p_, key)
            fh, fhe = ms(f_, key)
            den = (phe ** 2 + fhe ** 2) ** 0.5
            m[f"prefaceNlearn{tag}{kt}Rel"] = f"{100 * (ph / fh - 1):+.1f}"
            m[f"prefaceNlearn{tag}{kt}Sigma"] = f"{(ph - fh) / den:+.1f}" if den else "n/a"
        # J = SAT * RToF(per served). Emitting the middle term lets Section X-G locate the
        # loss -- whether the policy serves fewer requests or serves them staler -- instead
        # of reporting only the product. The residual is the identity's own check: it is
        # printed so a reader can confirm the decomposition rather than take it on trust.
        pr, pre = agg(per_served(p_))
        fr, fre = agg(per_served(f_))
        dre = (pre ** 2 + fre ** 2) ** 0.5
        d_sat = ms(p_, "SAT")[0] / ms(f_, "SAT")[0] - 1.0
        d_rtof = pr / fr - 1.0
        d_j = ms(p_, "RToF")[0] / ms(f_, "RToF")[0] - 1.0
        m[f"prefaceNlearn{tag}RToFRel"] = f"{100 * d_rtof:+.1f}"
        m[f"prefaceNlearn{tag}RToFSigma"] = f"{(pr - fr) / dre:+.1f}" if dre else "n/a"
        m[f"prefaceNlearn{tag}Resid"] = f"{100 * ((1 + d_sat) * (1 + d_rtof) - (1 + d_j)):+.2f}"

    # What the coverage floor costs on J *over and above* the online-price row. The paper's
    # point is that this is small: the J deficit is a property of self-configuration, not of
    # the floor, and quoting the two levels without their difference invites the reader to
    # attribute the whole -13% to coverage.
    if all(f"prefaceNlearn{t}JRel" in m for t in ("Floor", "Dual")):
        m["prefaceNlearnFloorJOverDual"] = (
            f"{abs(float(m['prefaceNlearnFloorJRel']) - float(m['prefaceNlearnDualJRel'])):.1f}")

    # Sign-stripped magnitudes, for prose that supplies the direction itself ("gives up X%").
    # Interpolating the signed macro there renders "gives up -14.1%", which reads as a gain.
    for tag in TAGS.values():
        for kt in ("J", "HR"):
            if f"prefaceNlearn{tag}{kt}Rel" in m:
                m[f"prefaceNlearn{tag}{kt}Mag"] = f"{abs(float(m[f'prefaceNlearn{tag}{kt}Rel'])):.1f}"

    # the stall: how far the un-remedied learner sits below the oracle, on its own arm
    o, e = ms(by[("oracle", "proposed")], "SAT")[0], ms(by[("estimated", "proposed")], "SAT")[0]
    d = ms(by[("estimated_dual", "proposed")], "SAT")[0]
    m["prefaceNlearnStall"] = f"{o - e:.3f}"
    m["prefaceNlearnRecovered"] = f"{100 * (d - e) / (o - e):.0f}"
    x = ms(by[("estimated_explore", "proposed")], "SAT")[0]
    m["prefaceNlearnExpRecovered"] = f"{100 * (x - e) / (o - e):.0f}"

    lines = ["% Section X-K at packet level, generated by results/paper/make_learned_numbers.py.",
             "% Do not hand-edit: rerun the generator. See docs/PAPER_RESULTS.md.", ""]
    for k in sorted(m):
        lines.append(f"\\newcommand{{\\{k}}}{{{m[k]}}}")
        print(f"  {k} = {m[k]}")
    DST.write_text("\n".join(lines) + "\n")
    print(f"\nwrote {DST} ({len(m)} macros)")


if __name__ == "__main__":
    main()
