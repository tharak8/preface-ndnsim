"""Generate results/preface-energy.tex: the probe cost in real energy units.

The paper's threshold is dimensionless -- it prices a probe at e_p and reports realised
energy in probes per slot. That is the right internal scale, but it leaves the joule
unanchored, and a reader cannot tell what a budget of five probes per slot asks of a battery.

This converts, once, from the per-state currents the paper already cites (Daneels et al.,
Sensors 18(2):437, 2018, dual-band OpenMote) to microjoules per probe, and from there to the
budget and the nominal operating point. It is a conversion from a published characterisation,
not a measurement of our own -- the paper says so where it quotes these numbers.

Every quantity below is either a platform constant (stated here, with its source) or derived
from one by arithmetic that is written out. Nothing is fitted.

    python3 make_energy_numbers.py
"""
from __future__ import annotations

from harness import BASE, OUT

# ---- platform constants -------------------------------------------------------------------
# Measured, not derived. Daneels et al., Sensors 18(2):437 (2018), Table 15: OpenMote-CC2538
# at 3.0 V, the nominal voltage of two series AA cells. These are whole-device figures with
# the CPU active, which is what a probe actually costs a mote -- a radio-only datasheet
# number would understate it by the CPU's share. The ratios the paper quotes fall out of
# them: 26.94/31.47 = 0.86 and 31.14/31.47 = 0.99, as printed.
V_SUPPLY = 3.0          # V
I_TX_MA = 31.47         # mA, CPU active + radio TX at 0 dBm
I_RX_MA = 26.94         # mA, CPU active + radio RX
I_LISTEN_MA = 31.14     # mA, CPU active + radio listening
I_SLEEP_MA = 0.00156    # mA, CPU in PM2 with the radio off -- negligible, as the paper says
# Daneels' own TSCH timeslot is 15 ms, which is an external check on the slot-length
# constraint below: a real deployment on this hardware already uses a slot of that order.
TSCH_SLOT_MS = 15.0

# ---- frame airtimes -----------------------------------------------------------------------
RATE_KBPS = 250.0       # IEEE 802.15.4 O-QPSK at 2.4 GHz
INTEREST_BYTES = 60     # a short NDN Interest plus MAC and PHY headers
DATA_BYTES = 127        # the 802.15.4 maximum PHY payload

P_TX = V_SUPPLY * I_TX_MA                 # mW
P_RX = V_SUPPLY * I_RX_MA
P_IDLE = V_SUPPLY * I_LISTEN_MA

TAU_TX = INTEREST_BYTES * 8.0 / RATE_KBPS   # ms  (bytes*8 / kbit/s = ms)
TAU_RX = DATA_BYTES * 8.0 / RATE_KBPS       # ms

# mW * ms = microjoules
E_ANSWERED = P_TX * TAU_TX + P_RX * TAU_RX          # e^R
TAU_WINDOW_PARITY = (P_RX * TAU_RX) / P_IDLE        # reply window that makes e^N = e^R
TAU_WINDOW_FOUR = (3.0 * E_ANSWERED + P_RX * TAU_RX) / P_IDLE   # window giving e^N/e^R = 4

SLOT_MS = float(BASE["slotMs"])
BUDGET_PROBES = float(BASE["probeBudget"])
from spec import NOMINAL_ENERGY
NOMINAL_PROBES = NOMINAL_ENERGY          # the nominal energy target, probes per minislot

# ---- the cell the lifetime is quoted against ----------------------------------------------
CELL_MAH = 2000.0        # 2x AA alkaline in series: 2000 mAh at 3.0 V
# Slot durations to tabulate. The slot is a parameter of the mapping, not of the model, and
# battery life scales linearly in it -- which is the point of showing a row per value rather
# than a single number. T_D = 40 slots, so the third column is the content lifetime it implies.
SLOTS_MS = [10.0, 100.0, 1000.0, 10000.0]
TD_SLOTS = 40


def main():
    airtime = TAU_TX + TAU_RX            # radio-active time per answered probe, ms
    m = {
        "prefaceNengVolts": f"{V_SUPPLY:.1f}",
        "prefaceNengPtx": f"{P_TX:.0f}",
        "prefaceNengPrx": f"{P_RX:.0f}",
        "prefaceNengPidle": f"{P_IDLE:.0f}",
        "prefaceNengTauTx": f"{TAU_TX:.1f}",
        "prefaceNengTauRx": f"{TAU_RX:.1f}",
        "prefaceNengProbe": f"{E_ANSWERED:.0f}",                 # microjoules per answered probe
        "prefaceNengProbeMilli": f"{E_ANSWERED / 1000.0:.2f}",   # millijoules
        "prefaceNengWindowParity": f"{TAU_WINDOW_PARITY:.1f}",
        "prefaceNengWindowFour": f"{TAU_WINDOW_FOUR:.0f}",
        # the budget and the nominal point, in energy rather than in probe counts
        "prefaceNnomTarget": f"{NOMINAL_PROBES:g}",                               # probes/minislot
        "prefaceNengBudgetSlot": f"{BUDGET_PROBES * E_ANSWERED / 1000.0:.2f}",   # mJ per minislot, the radio ceiling
        "prefaceNengNomSlot": f"{NOMINAL_PROBES * E_ANSWERED / 1000.0:.2f}",     # mJ per slot
        "prefaceNengBudgetPower": f"{BUDGET_PROBES * E_ANSWERED / SLOT_MS:.0f}", # mW at this slot
        "prefaceNengNomPower": f"{NOMINAL_PROBES * E_ANSWERED / SLOT_MS:.0f}",   # mW
        # the airtime a probe occupies, which bounds how many fit in a slot
        "prefaceNengAirtime": f"{airtime:.1f}",
        "prefaceNengSlotMin": f"{NOMINAL_PROBES * airtime:.0f}",   # ms a slot must span
        "prefaceNengSlotMs": f"{SLOT_MS:.0f}",
        "prefaceNengItx": f"{I_TX_MA:.1f}",
        "prefaceNengIrx": f"{I_RX_MA:.1f}",
        "prefaceNengIlisten": f"{I_LISTEN_MA:.1f}",
        "prefaceNengTschSlot": f"{TSCH_SLOT_MS:.0f}",
    }
    # ---- battery life at the nominal operating point --------------------------------------
    # Radio energy the policy spends on probing, only: sleep, sensing and everything the
    # budget does not constrain are excluded, so these are an upper bound on lifetime from
    # this cause and not a device power budget.
    rows = []
    for slot_ms in SLOTS_MS:
        power_mw = NOMINAL_PROBES * E_ANSWERED / slot_ms     # uJ/ms = mW
        current_ma = power_mw / V_SUPPLY
        days = CELL_MAH / current_ma / 24.0
        td_s = TD_SLOTS * slot_ms / 1000.0
        td = f"{td_s:.1f}\\,s" if td_s < 60 else f"{td_s / 60:.0f}\\,min"
        slot = f"{slot_ms:.0f}\\,ms" if slot_ms < 1000 else f"{slot_ms / 1000:.0f}\\,s"
        life = f"{days:.1f}" if days < 10 else f"{days:.0f}"
        rows.append(f"{slot} & {td} & {current_ma:.2f} & {life} \\\\%")
    # Each row ends in a comment char to swallow the newline -- except the last, whose comment
    # would otherwise swallow the closing brace of the \newcommand itself.
    rows[-1] = rows[-1].rstrip("%")
    m["prefaceNengBatteryRows"] = "\n".join(rows)
    m["prefaceNengCellMah"] = f"{CELL_MAH:.0f}"
    # Section III-E's prose quotes two of these rows by name. Emit them separately so the
    # sentence cannot drift from the table when a constant above changes.
    for slot_ms, tag in ((10.0, "TenMs"), (1000.0, "OneSec")):
        d = CELL_MAH / ((NOMINAL_PROBES * E_ANSWERED / slot_ms) / V_SUPPLY) / 24.0
        m[f"prefaceNengLife{tag}"] = f"{d:.1f}" if d < 10 else f"{d:.0f}"
        m[f"prefaceNengLife{tag}Months"] = f"{d / 30.44:.0f}"
    m["prefaceNengTdSlots"] = str(TD_SLOTS)

    lines = ["% Probe energy in real units, generated by results/paper/make_energy_numbers.py.",
             "% A conversion from published per-state currents, not a measurement.",
             "% Do not hand-edit: rerun the generator.", ""]
    for k in sorted(m):
        lines.append(f"\\newcommand{{\\{k}}}{{{m[k]}}}")
        print(f"  {k} = {m[k]}")
    dst = OUT.parent.parent / "python_code" / "2026_Forwarding" / "results" / "preface-energy.tex"
    dst.write_text("\n".join(lines) + "\n")
    print(f"\nwrote {dst} ({len(m)} macros)")


if __name__ == "__main__":
    main()
