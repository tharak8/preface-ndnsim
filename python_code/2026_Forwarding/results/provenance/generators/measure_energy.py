"""Turn a bench current-monitor trace into the paper's energy macros.

Section III-E currently converts to joules from a *published* characterisation (Daneels et al.),
and says so: no hardware anchors it. This script closes that gap. Point it at a current trace
of a real probe exchange and it writes results/preface-energy.tex with the same macro names
make_energy_numbers.py emits, so every energy figure in the paper becomes measured and the
sentence "no hardware anchors it" can be deleted rather than reworded.

    python3 measure_energy.py trace.csv --answered 20 --unanswered 20

------------------------------------------------------------------------------------------
MEASUREMENT PROTOCOL
------------------------------------------------------------------------------------------
Hardware: any mote whose radio the strategy's probe maps onto -- OpenMote-B (CC2538) or
nRF52840 -- plus a current monitor able to resolve the transmit burst. tau_tx is ~1.9 ms at
802.15.4 rates, so sample at >= 10 kHz; a Nordic PPK II (77 ksps) or Otii Arc is ample, and a
shunt plus scope works if you can trigger cleanly.

What to capture. Two exchanges, repeated; n = 20 each is enough to put a useful interval on
the mean, and the referee report says so explicitly.

  answered    router transmits an Interest, producer replies, router receives the Data.
              Bounds e^R. Start the window when current leaves the sleep floor for the
              transmit burst; end it when it returns to the floor after the receive burst.

  unanswered  router transmits the same Interest to a producer that is asleep, holds the
              receiver open for the reply window, then drops back to sleep.
              Bounds e^N. Same start; end when current returns to the floor.

Keep the radio's transmit power, data rate and frame sizes the same across both, and the same
as the paper quotes (a ~60 B Interest, a 127 B Data, 0 dBm). If your platform differs, change
INTEREST_BYTES / DATA_BYTES in make_energy_numbers.py to match so the datasheet path and the
measured path describe the same exchange.

Trace format. A two-column CSV with a header, time and current:

    t_s,i_a            seconds, amperes         (or)
    t_ms,i_ma          milliseconds, milliamps

Column names are sniffed from the header; units follow the name. One file may hold many
exchanges back to back -- the script segments them by the sleep floor, so you can capture a
long run and let it find the bursts.

Energy per exchange is the integral of v * i dt over the window, with the sleep floor
subtracted so what is reported is the energy the probe *costs*, not the device's standing
draw. That matches the model, which prices the probe and not the node.
"""
from __future__ import annotations

import argparse
import csv
import statistics as st

from harness import BASE, OUT

V_SUPPLY = 3.0           # V; override with --volts if the bench differs
FLOOR_QUANTILE = 0.10    # current below this quantile is taken as the sleep floor
BURST_FACTOR = 3.0       # a sample is "active" above this multiple of the floor
MIN_GAP_MS = 1.0         # sleep this long separates two exchanges


def load(path):
    rows = list(csv.DictReader(open(path)))
    if not rows:
        raise SystemExit(f"{path}: empty")
    cols = {c.lower(): c for c in rows[0]}
    tcol = next((cols[c] for c in ("t_s", "t_ms", "time", "timestamp") if c in cols), None)
    icol = next((cols[c] for c in ("i_a", "i_ma", "current", "amps") if c in cols), None)
    if tcol is None or icol is None:
        raise SystemExit(f"{path}: need a time and a current column, found {list(rows[0])}")
    tscale = 1.0 if tcol.lower() in ("t_ms",) else 1000.0      # -> milliseconds
    iscale = 1.0 if icol.lower() in ("i_ma",) else 1000.0      # -> milliamps
    t = [float(r[tcol]) * tscale for r in rows]
    i = [float(r[icol]) * iscale for r in rows]
    return t, i


def segment(t, i):
    """Split the trace into active bursts separated by at least MIN_GAP_MS of sleep."""
    order = sorted(i)
    floor = order[int(FLOOR_QUANTILE * (len(order) - 1))]
    thresh = max(floor * BURST_FACTOR, floor + 0.5)
    bursts, start, last_active = [], None, None
    for k, (tk, ik) in enumerate(zip(t, i)):
        if ik > thresh:
            if start is None:
                start = k
            last_active = k
        elif start is not None and tk - t[last_active] >= MIN_GAP_MS:
            bursts.append((start, last_active))
            start = None
    if start is not None:
        bursts.append((start, last_active))
    return bursts, floor


def energy_uj(t, i, a, b, floor, volts):
    """Trapezoidal integral of v*(i - floor) dt over [a,b], in microjoules.

    The sleep floor is subtracted so the figure is what the probe costs, not what the node
    draws -- which is the quantity the model prices.
    """
    e = 0.0
    for k in range(a, b):
        dt = t[k + 1] - t[k]                       # ms
        mid = 0.5 * ((i[k] - floor) + (i[k + 1] - floor))   # mA
        e += volts * max(0.0, mid) * dt            # V * mA * ms = uJ
    return e


def summarise(name, vals):
    mean = st.mean(vals)
    sem = st.stdev(vals) / len(vals) ** 0.5 if len(vals) > 1 else 0.0
    print(f"  {name:12} n={len(vals):3}  {mean:8.1f} +/- {sem:.1f} uJ")
    return mean, sem


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trace", help="current-monitor CSV")
    ap.add_argument("--answered", type=int, required=True,
                    help="how many leading bursts are answered exchanges")
    ap.add_argument("--unanswered", type=int, required=True,
                    help="how many bursts after those are unanswered exchanges")
    ap.add_argument("--volts", type=float, default=V_SUPPLY)
    ap.add_argument("--dry-run", action="store_true", help="report, write nothing")
    a = ap.parse_args()

    t, i = load(a.trace)
    bursts, floor = segment(t, i)
    need = a.answered + a.unanswered
    print(f"{a.trace}: {len(t)} samples, sleep floor {floor:.3f} mA, "
          f"{len(bursts)} bursts found (need {need})")
    if len(bursts) < need:
        raise SystemExit("fewer bursts than declared -- check the trigger or MIN_GAP_MS")

    eR = [energy_uj(t, i, s, e, floor, a.volts) for s, e in bursts[:a.answered]]
    eN = [energy_uj(t, i, s, e, floor, a.volts)
          for s, e in bursts[a.answered:a.answered + a.unanswered]]
    print("measured, sleep floor removed:")
    mR, sR = summarise("answered", eR)
    mN, sN = summarise("unanswered", eN)
    print(f"  premium e^N/e^R = {mN / mR:.2f}")

    slot_ms = float(BASE["slotMs"])
    budget = float(BASE["probeBudget"])
    nominal = 2.16
    m = {
        "prefaceNengProbe": f"{mR:.0f}", "prefaceNengProbeMilli": f"{mR / 1000.0:.2f}",
        "prefaceNengProbeSem": f"{sR:.0f}", "prefaceNengProbeN": str(len(eR)),
        "prefaceNengUnansMilli": f"{mN / 1000.0:.2f}", "prefaceNengUnansSem": f"{sN:.0f}",
        "prefaceNengPremium": f"{mN / mR:.2f}",
        "prefaceNengBudgetSlot": f"{budget * mR / 1000.0:.2f}",
        "prefaceNengNomSlot": f"{nominal * mR / 1000.0:.2f}",
        "prefaceNengBudgetPower": f"{budget * mR / slot_ms:.0f}",
        "prefaceNengNomPower": f"{nominal * mR / slot_ms:.0f}",
        "prefaceNengVolts": f"{a.volts:.1f}",
        "prefaceNengSlotMs": f"{slot_ms:.0f}",
        "prefaceNengMeasured": "1",     # \ifnum test in III-E: measured, not converted
    }
    if a.dry_run:
        print("\n--dry-run: nothing written")
        return
    dst = OUT.parent.parent / "python_code" / "2026_Forwarding" / "results" / "preface-energy.tex"
    dst.write_text("\n".join(
        ["% Probe energy MEASURED on hardware by results/paper/measure_energy.py.",
         f"% Source trace: {a.trace}. Do not hand-edit: rerun the script.", ""] +
        [f"\\newcommand{{\\{k}}}{{{m[k]}}}" for k in sorted(m)]) + "\n")
    print(f"\nwrote {dst} ({len(m)} macros)")
    print("Section III-E's 'no hardware anchors it' sentence can now be deleted, and the "
          "battery table re-derived from the measured e^R.")


if __name__ == "__main__":
    main()
