"""Generate results/pacer-energy.tex: the probe cost in real energy units.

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
# Daneels et al. report per-state draw for the OpenMote-B. The paper already quotes the
# ratios; these are the absolutes they are ratios of, for the 2.4 GHz CC2538 interface.
V_SUPPLY = 3.0          # V
I_TX_MA = 24.0          # mA, transmit at 0 dBm
RATIO_RX = 0.86         # receive / transmit, 2.4 GHz  (quoted in the paper)
RATIO_IDLE = 0.99       # idle listening / transmit, 2.4 GHz  (quoted in the paper)

# ---- frame airtimes -----------------------------------------------------------------------
RATE_KBPS = 250.0       # IEEE 802.15.4 O-QPSK at 2.4 GHz
INTEREST_BYTES = 60     # a short NDN Interest plus MAC and PHY headers
DATA_BYTES = 127        # the 802.15.4 maximum PHY payload

P_TX = V_SUPPLY * I_TX_MA                 # mW
P_RX = RATIO_RX * P_TX
P_IDLE = RATIO_IDLE * P_TX

TAU_TX = INTEREST_BYTES * 8.0 / RATE_KBPS   # ms  (bytes*8 / kbit/s = ms)
TAU_RX = DATA_BYTES * 8.0 / RATE_KBPS       # ms

# mW * ms = microjoules
E_ANSWERED = P_TX * TAU_TX + P_RX * TAU_RX          # e^R
TAU_WINDOW_PARITY = (P_RX * TAU_RX) / P_IDLE        # reply window that makes e^N = e^R
TAU_WINDOW_FOUR = (3.0 * E_ANSWERED + P_RX * TAU_RX) / P_IDLE   # window giving e^N/e^R = 4

SLOT_MS = float(BASE["slotMs"])
BUDGET_PROBES = float(BASE["probeBudget"])
NOMINAL_PROBES = 2.16                    # \pacerNnomEnergyPacer, the realised nominal point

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
        "pacerNengVolts": f"{V_SUPPLY:.1f}",
        "pacerNengPtx": f"{P_TX:.0f}",
        "pacerNengPrx": f"{P_RX:.0f}",
        "pacerNengPidle": f"{P_IDLE:.0f}",
        "pacerNengTauTx": f"{TAU_TX:.1f}",
        "pacerNengTauRx": f"{TAU_RX:.1f}",
        "pacerNengProbe": f"{E_ANSWERED:.0f}",                 # microjoules per answered probe
        "pacerNengProbeMilli": f"{E_ANSWERED / 1000.0:.2f}",   # millijoules
        "pacerNengWindowParity": f"{TAU_WINDOW_PARITY:.1f}",
        "pacerNengWindowFour": f"{TAU_WINDOW_FOUR:.0f}",
        # the budget and the nominal point, in energy rather than in probe counts
        "pacerNengBudgetSlot": f"{BUDGET_PROBES * E_ANSWERED / 1000.0:.2f}",   # mJ per slot
        "pacerNengNomSlot": f"{NOMINAL_PROBES * E_ANSWERED / 1000.0:.2f}",     # mJ per slot
        "pacerNengBudgetPower": f"{BUDGET_PROBES * E_ANSWERED / SLOT_MS:.0f}", # mW at this slot
        "pacerNengNomPower": f"{NOMINAL_PROBES * E_ANSWERED / SLOT_MS:.0f}",   # mW
        # the airtime a probe occupies, which bounds how many fit in a slot
        "pacerNengAirtime": f"{airtime:.1f}",
        "pacerNengSlotMin": f"{NOMINAL_PROBES * airtime:.0f}",   # ms a slot must span
        "pacerNengSlotMs": f"{SLOT_MS:.0f}",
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
    m["pacerNengBatteryRows"] = "\n".join(rows)
    m["pacerNengCellMah"] = f"{CELL_MAH:.0f}"
    m["pacerNengTdSlots"] = str(TD_SLOTS)

    lines = ["% Probe energy in real units, generated by results/paper/make_energy_numbers.py.",
             "% A conversion from published per-state currents, not a measurement.",
             "% Do not hand-edit: rerun the generator.", ""]
    for k in sorted(m):
        lines.append(f"\\newcommand{{\\{k}}}{{{m[k]}}}")
        print(f"  {k} = {m[k]}")
    dst = OUT.parent.parent / "python_code" / "2026_Forwarding" / "results" / "pacer-energy.tex"
    dst.write_text("\n".join(lines) + "\n")
    print(f"\nwrote {dst} ({len(m)} macros)")


if __name__ == "__main__":
    main()
