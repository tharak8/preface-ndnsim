"""Generate results/preface-referee.tex: the contended-medium (B3) and time-to-service (M4)
numbers. Reads contention/contention_runs.csv and delay_percentiles/curves_runs.csv.

Do not hand-edit the output: rerun this.
"""
from __future__ import annotations

import csv, math, statistics as st
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "python_code" / "2026_Forwarding" / "results" / "preface-referee.tex"


from harness import arm_label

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
    d, n = group("contention/contention_runs.csv", lambda r: (arm_label(r), float(r["lam"])))
    m["prefaceNconNruns"] = str(n)
    fr = defaultdict(list)
    for (arm, lam), v in d.items():
        iss = mean(col(v, "issued"))
        fr[arm].append((mean(col(v, "probes_out")), mean(col(v, "SAT")), lam,
                        mean(col(v, "probes")), mean(col(v, "probe_successes")),
                        mean(col(v, "mean_delay_slots")), mean(col(v, "p95_delay_slots")),
                        mean(col(v, "J")) / iss if iss else float("nan")))
    for a in fr:
        fr[a].sort()

    # PreFACE against the best FRESH point at or below its own energy, at every setting where
    # either actually probes.
    wins = tot = 0
    for e, sat, lam, *_ in fr["preface"]:
        if e <= 0:
            continue
        cand = [x for x in fr["fresh"] if x[0] <= e * 1.05]
        best = max((c[1] for c in cand), default=0.0)
        tot += 1
        wins += sat > best
    m["prefaceNconPrefaceWins"] = str(wins)
    m["prefaceNconPrefaceOf"] = str(tot)

    br = fr["best-route"][0]
    m["prefaceNconBrSAT"] = f"{br[1]:.3f}"
    m["prefaceNconBrEnergy"] = f"{br[0]:.0f}"
    m["prefaceNconBrDelay"] = f"{br[5]:.0f}"
    m["prefaceNconBrDelayP95"] = f"{br[6]:.0f}"
    # the priced arm at the energy closest to BestRoute's own
    near = min((x for x in fr["preface"] if x[0] > 0), key=lambda x: abs(x[0] - br[0]))
    m["prefaceNconPaSAT"] = f"{near[1]:.3f}"
    m["prefaceNconPaEnergy"] = f"{near[0]:.0f}"
    succ = [100 * s / p for _e, _s, _l, p, s, *_ in fr["preface"] if p > 0]
    m["prefaceNconSuccLo"] = f"{min(succ):.1f}"
    m["prefaceNconSuccHi"] = f"{max(succ):.1f}"
    m["prefaceNconRttSlots"] = f"{br[5]:.0f}"

    # The objective, which is the comparison the medium does *not* overturn. Satisfaction and
    # delivered freshness decouple here: the round trip is far longer than the content
    # lifetime, so BestRoute's satisfaction is bought with copies that have already expired.
    m["prefaceNconBrJ"] = f"{br[7]:.3f}"
    m["prefaceNconPaJHi"] = f"{max(x[7] for x in fr['preface']):.3f}"
    m["prefaceNconFrJHi"] = f"{max(x[7] for x in fr['fresh']):.3f}"
    jwins = jtot = 0
    for e, _sat, _lam, _p, _s, _d, _p95, j in fr["preface"]:
        if e <= 0:
            continue
        cand = [x[7] for x in fr["fresh"] if 0 < x[0] <= e * 1.05]
        if not cand:
            continue
        jtot += 1
        jwins += j > max(cand)
    m["prefaceNconPrefaceJWins"] = str(jwins)
    m["prefaceNconPrefaceJOf"] = str(jtot)
    # T_D in slots on this medium: period 0.4 s at a 40 ms slot.
    m["prefaceNconTdSlots"] = "10"
    m["prefaceNconRttOverTd"] = f"{br[5] / 10.0:.1f}"

    # ---- M4: time to service ----------------------------------------------------------
    d, n = group("delay_percentiles/curves_runs.csv", lambda r: (arm_label(r), r["X"]))
    m["prefaceNdelNruns"] = str(n)
    stats = {k: {c: mean(col(v, c)) for c in
                 ("mean_energy_per_slot", "SAT", "mean_delay_slots", "p50_delay_slots",
                  "p95_delay_slots", "p99_delay_slots")} for k, v in d.items()}
    brd = stats[("best-route", "10")]
    m["prefaceNdelBrMean"] = f"{brd['mean_delay_slots']:.1f}"
    m["prefaceNdelBrP50"] = f"{brd['p50_delay_slots']:.1f}"
    m["prefaceNdelBrP95"] = f"{brd['p95_delay_slots']:.0f}"
    m["prefaceNdelBrP99"] = f"{brd['p99_delay_slots']:.0f}"
    m["prefaceNdelBrEnergy"] = f"{brd['mean_energy_per_slot']:.2f}"
    # PreFACE read off its frontier at BestRoute's own energy
    pac = min((k for k in stats if k[0] == "preface"),
              key=lambda k: abs(stats[k]["mean_energy_per_slot"] - brd["mean_energy_per_slot"]))
    pd = stats[pac]
    m["prefaceNdelPaMean"] = f"{pd['mean_delay_slots']:.2f}"
    m["prefaceNdelPaP50"] = f"{pd['p50_delay_slots']:.2f}"
    m["prefaceNdelPaP95"] = f"{pd['p95_delay_slots']:.2f}"
    m["prefaceNdelPaP99"] = f"{pd['p99_delay_slots']:.2f}"
    m["prefaceNdelPaEnergy"] = f"{pd['mean_energy_per_slot']:.2f}"
    m["prefaceNdelP99Ratio"] = f"{brd['p99_delay_slots'] / pd['p99_delay_slots']:.0f}"
    # the nominal operating point: the frontier's price grid need not contain the nominal
    # calibration (harness.LAM_FIXED), so read the point nearest the nominal energy target
    from spec import NOMINAL_ENERGY
    nom = stats[min((k for k in stats if k[0] == "preface"),
                    key=lambda k: abs(stats[k]["mean_energy_per_slot"] - NOMINAL_ENERGY))]
    m["prefaceNdelNomP50"] = f"{nom['p50_delay_slots']:.2f}"
    m["prefaceNdelNomP95"] = f"{nom['p95_delay_slots']:.2f}"
    m["prefaceNdelNomP99"] = f"{nom['p99_delay_slots']:.2f}"
    # BestRoute's p50 against the content lifetime
    m["prefaceNdelBrP50OverTd"] = f"{brd['p50_delay_slots'] / 40.0:.1f}"

    # LaTeX control sequences take letters only, so digits in a macro name are spelled out,
    # matching preface-numbers.tex's own convention (prefaceNadvSATBone, prefaceNpopNEightySATRel).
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
