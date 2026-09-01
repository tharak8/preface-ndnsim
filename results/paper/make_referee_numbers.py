"""Generate results/pacer-referee.tex: the contended-medium (B3) and time-to-service (M4)
numbers. Reads contention/contention_runs.csv and delay_percentiles/curves_runs.csv.

Do not hand-edit the output: rerun this.
"""
from __future__ import annotations

import csv, math, statistics as st
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "python_code" / "2026_Forwarding" / "results" / "pacer-referee.tex"


def mean(v):
    v = [x for x in v if x == x]
    return st.mean(v) if v else float("nan")


def group(path, keyf):
    rows = [r for r in csv.DictReader(open(HERE / path)) if r["rc"] == "0"]
    d = defaultdict(list)
    for r in rows:
        d[keyf(r)].append(r)
    return d, len(rows)


def col(v, c):
    out = []
    for r in v:
        try:
            out.append(float(r[c]))
        except (KeyError, ValueError, TypeError):
            pass
    return out


def main():
    m = {}

    # ---- B3: contended 802.15.4 -------------------------------------------------------
    d, n = group("contention/contention_runs.csv", lambda r: (r["arm"], float(r["lam"])))
    m["pacerNconNruns"] = str(n)
    fr = defaultdict(list)
    for (arm, lam), v in d.items():
        iss = mean(col(v, "issued"))
        fr[arm].append((mean(col(v, "probes_out")), mean(col(v, "SAT")), lam,
                        mean(col(v, "probes")), mean(col(v, "probe_successes")),
                        mean(col(v, "mean_delay_slots")), mean(col(v, "p95_delay_slots")),
                        mean(col(v, "J")) / iss if iss else float("nan")))
    for a in fr:
        fr[a].sort()

    # PACER against the best FRESH point at or below its own energy, at every setting where
    # either actually probes.
    wins = tot = 0
    for e, sat, lam, *_ in fr["pacer"]:
        if e <= 0:
            continue
        cand = [x for x in fr["fresh"] if x[0] <= e * 1.05]
        best = max((c[1] for c in cand), default=0.0)
        tot += 1
        wins += sat > best
    m["pacerNconPacerWins"] = str(wins)
    m["pacerNconPacerOf"] = str(tot)

    br = fr["best-route"][0]
    m["pacerNconBrSAT"] = f"{br[1]:.3f}"
    m["pacerNconBrEnergy"] = f"{br[0]:.0f}"
    m["pacerNconBrDelay"] = f"{br[5]:.0f}"
    m["pacerNconBrDelayP95"] = f"{br[6]:.0f}"
    # the priced arm at the energy closest to BestRoute's own
    near = min((x for x in fr["pacer"] if x[0] > 0), key=lambda x: abs(x[0] - br[0]))
    m["pacerNconPaSAT"] = f"{near[1]:.3f}"
    m["pacerNconPaEnergy"] = f"{near[0]:.0f}"
    succ = [100 * s / p for _e, _s, _l, p, s, *_ in fr["pacer"] if p > 0]
    m["pacerNconSuccLo"] = f"{min(succ):.1f}"
    m["pacerNconSuccHi"] = f"{max(succ):.1f}"
    m["pacerNconRttSlots"] = f"{br[5]:.0f}"

    # The objective, which is the comparison the medium does *not* overturn. Satisfaction and
    # delivered freshness decouple here: the round trip is far longer than the content
    # lifetime, so BestRoute's satisfaction is bought with copies that have already expired.
    m["pacerNconBrJ"] = f"{br[7]:.3f}"
    m["pacerNconPaJHi"] = f"{max(x[7] for x in fr['pacer']):.3f}"
    m["pacerNconFrJHi"] = f"{max(x[7] for x in fr['fresh']):.3f}"
    jwins = jtot = 0
    for e, _sat, _lam, _p, _s, _d, _p95, j in fr["pacer"]:
        if e <= 0:
            continue
        cand = [x[7] for x in fr["fresh"] if 0 < x[0] <= e * 1.05]
        if not cand:
            continue
        jtot += 1
        jwins += j > max(cand)
    m["pacerNconPacerJWins"] = str(jwins)
    m["pacerNconPacerJOf"] = str(jtot)
    # T_D in slots on this medium: period 0.4 s at a 40 ms slot.
    m["pacerNconTdSlots"] = "10"
    m["pacerNconRttOverTd"] = f"{br[5] / 10.0:.1f}"

    # ---- M4: time to service ----------------------------------------------------------
    d, n = group("delay_percentiles/curves_runs.csv", lambda r: (r["arm"], r["X"]))
    m["pacerNdelNruns"] = str(n)
    stats = {k: {c: mean(col(v, c)) for c in
                 ("mean_energy_per_slot", "SAT", "mean_delay_slots", "p50_delay_slots",
                  "p95_delay_slots", "p99_delay_slots")} for k, v in d.items()}
    brd = stats[("best-route", "10")]
    m["pacerNdelBrMean"] = f"{brd['mean_delay_slots']:.1f}"
    m["pacerNdelBrP50"] = f"{brd['p50_delay_slots']:.1f}"
    m["pacerNdelBrP95"] = f"{brd['p95_delay_slots']:.0f}"
    m["pacerNdelBrP99"] = f"{brd['p99_delay_slots']:.0f}"
    m["pacerNdelBrEnergy"] = f"{brd['mean_energy_per_slot']:.2f}"
    # PACER read off its frontier at BestRoute's own energy
    pac = min((k for k in stats if k[0] == "pacer"),
              key=lambda k: abs(stats[k]["mean_energy_per_slot"] - brd["mean_energy_per_slot"]))
    pd = stats[pac]
    m["pacerNdelPaMean"] = f"{pd['mean_delay_slots']:.2f}"
    m["pacerNdelPaP50"] = f"{pd['p50_delay_slots']:.2f}"
    m["pacerNdelPaP95"] = f"{pd['p95_delay_slots']:.2f}"
    m["pacerNdelPaP99"] = f"{pd['p99_delay_slots']:.2f}"
    m["pacerNdelPaEnergy"] = f"{pd['mean_energy_per_slot']:.2f}"
    m["pacerNdelP99Ratio"] = f"{brd['p99_delay_slots'] / pd['p99_delay_slots']:.0f}"
    # the nominal operating point
    nom = stats[("pacer", "1.593")]
    m["pacerNdelNomP50"] = f"{nom['p50_delay_slots']:.2f}"
    m["pacerNdelNomP95"] = f"{nom['p95_delay_slots']:.2f}"
    m["pacerNdelNomP99"] = f"{nom['p99_delay_slots']:.2f}"
    # BestRoute's p50 against the content lifetime
    m["pacerNdelBrP50OverTd"] = f"{brd['p50_delay_slots'] / 40.0:.1f}"

    # LaTeX control sequences take letters only, so digits in a macro name are spelled out,
    # matching pacer-numbers.tex's own convention (pacerNadvSATBone, pacerNpopNEightySATRel).
    digits = {"P50": "Pfifty", "P95": "Pninetyfive", "P99": "Pninetynine"}
    for old, new in list(digits.items()):
        for k in [k for k in m if old in k]:
            m[k.replace(old, new)] = m.pop(k)

    out = ["% Contended-medium and time-to-service numbers, generated by",
           "% results/paper/make_referee_numbers.py. Do not hand-edit: rerun the generator.",
           f"% Sources: contention/contention_runs.csv, delay_percentiles/curves_runs.csv.", ""]
    out += [f"\\newcommand{{\\{k}}}{{{m[k]}}}" for k in sorted(m)]
    OUT.write_text("\n".join(out) + "\n")
    print(f"wrote {OUT} ({len(m)} macros)")
    for k in sorted(m):
        print(f"  {k} = {m[k]}")


if __name__ == "__main__":
    main()
