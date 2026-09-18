#!/usr/bin/env python3
"""
Runs the lr-wpan contention scenario (examples/ndn-preface-contention.cpp) across the three
comparison arms in can-we-address-the-cozy-acorn.md Sec. 4 -- PreFACE (preface), FRESH, and
stock NFD BestRoute -- at several seeds each, and writes:

  results/raw/contention/<arm>/seed_<n>/{app-delays.txt,cs-trace.txt,rate-trace.txt,
                                         energy-trace.txt}
  results/csv/contention_comparison_per_seed.csv   -- one row per (arm, seed)
  results/csv/contention_comparison.csv            -- one row per arm, mean +/- std over seeds
  results/plots/contention_comparison.png          -- bar charts with error bars (std over seeds)

This is Verification steps 3-4 of the plan: does the probe-count ordering survive real
802.15.4 CSMA-CA contention, backoff and collisions, and what e^N/e^R does the router's radio
actually measure. Multi-seed (default 5), so the ordering comparison has some statistical
footing -- still a small N per arm (see the printed caveat), not a final claim.

Run from anywhere; paths are resolved relative to this file.
"""
import os
import subprocess
import shutil
import sys
from pathlib import Path

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO = Path(__file__).resolve().parent.parent
NS3 = REPO / "ns-3"
BIN = NS3 / "build/src/ndnSIM/examples/ns3.35-ndn-preface-contention-debug"
LIBDIR = NS3 / "build/lib"
RESULTS = REPO / "results"
RAW = RESULTS / "raw" / "contention"
CSV_DIR = RESULTS / "csv"
PLOTS = RESULTS / "plots"

# period=0.4 (T_D=400ms per the plan's Sec. 2 mapping) and higher demand (nConsumers=75,
# gamma=0.1, vs. the point-to-point baseline's 50/0.05) than results/README.md's p2p baseline --
# both changed from that baseline specifically so the preface/fresh arms can actually diverge;
# see ndn-preface-contention.cpp's periodSeconds comment for why period=1.0 was a bad default
# (it made a name's first-ever probe identical between the two arms by coincidence). lambda=0.02
# per ndn-preface-contention.cpp's lambda comment -- 0.1 (re-checked after the oracle-info gain
# fix) reproducibly crashes several seeds via a pre-existing NFD NameTree/FIB bug under heavy
# PIT churn; 0.02 verified clean across --RngRun 1-5, but *too* low -- the abandonment
# threshold never binds at that lambda regardless of rho_c, so preface and fresh forward
# everything and come out bit-identical again (same symptom as the period=1.0 bug, different
# cause). 0.05 verified both clean across --RngRun 1-5 *and* actually differentiates the arms.
BASE_ARGS = dict(nProducers=20, nConsumers=75, gamma=0.1, zipfS=0.8, period=0.4,
                 cacheSize=10, probeBudget=5, lambda_=0.05, dutyLow=0.3, dutyHigh=0.9,
                 linkLow=0.5, linkHigh=0.95, simSeconds=120, payloadSize=20, areaRadius=5.0)

ARMS = ["preface", "fresh", "best-route"]
SEEDS = [1, 2, 3, 4, 5]

ARM_COLORS = {"preface": "tab:blue", "fresh": "tab:orange", "best-route": "tab:green"}


def run_arm(arm, seed):
    params = dict(BASE_ARGS)
    params["strategy"] = arm

    outdir = RAW / arm / f"seed_{seed}"
    if outdir.exists():
        shutil.rmtree(outdir)
    outdir.mkdir(parents=True)

    args = [str(BIN)]
    for key, value in params.items():
        flag = "lambda" if key == "lambda_" else key
        args.append(f"--{flag}={value}")
    args.append(f"--RngRun={seed}")

    env = dict(os.environ, DYLD_LIBRARY_PATH=str(LIBDIR))
    result = subprocess.run(args, cwd=outdir, env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if result.returncode != 0:
        raise RuntimeError(f"run {arm} seed {seed} failed (exit {result.returncode}):\n"
                           f"{result.stderr.decode(errors='replace')}")
    return outdir


def load_delays(outdir):
    df = pd.read_csv(outdir / "app-delays.txt", sep="\t")
    return df[df["Type"] == "FullDelay"].copy()


def issued_count(outdir, n_producers, n_consumers):
    rates = pd.read_csv(outdir / "rate-trace.txt", sep="\t")
    lo, hi = n_producers + 1, n_producers + n_consumers
    mask = (rates["Node"].between(lo, hi)
            & (rates["FaceDescr"] == "appFace://")
            & (rates["Type"] == "InInterests"))
    return int(rates.loc[mask, "PacketRaw"].sum())


def load_energy(outdir):
    return pd.read_csv(outdir / "energy-trace.txt", sep="\t")


def summarize(arm, seed, outdir):
    delays = load_delays(outdir)
    issued = issued_count(outdir, BASE_ARGS["nProducers"], BASE_ARGS["nConsumers"])
    delivered = len(delays)
    energy = load_energy(outdir)
    router = energy.iloc[0]  # router is wirelessNodes index 0 -> node 0

    probes_answered = int(router["probesAnswered"])
    probes_unanswered = int(router["probesUnanswered"])
    probes_issued = probes_answered + probes_unanswered
    e_answered_mean = router["answeredEnergyJ"] / probes_answered if probes_answered else float("nan")
    e_unanswered_mean = (router["unansweredEnergyJ"] / probes_unanswered
                         if probes_unanswered else float("nan"))

    return dict(
        arm=arm,
        seed=seed,
        issued=issued,
        delivered=delivered,
        sat=delivered / issued if issued else float("nan"),
        mean_delay_s=delays["DelayS"].mean() if delivered else float("nan"),
        probes_issued=probes_issued,
        probes_per_served=probes_issued / delivered if delivered else float("nan"),
        wasted_probe_fraction=probes_unanswered / probes_issued if probes_issued else float("nan"),
        total_router_energy_j=energy["totalEnergyJ"].sum(),  # router + all producers' radios
        router_only_energy_j=router["totalEnergyJ"],
        measured_eN_over_eR=(e_unanswered_mean / e_answered_mean
                             if probes_answered and probes_unanswered else float("nan")),
    )


def main():
    if not BIN.exists():
        sys.exit(f"binary not found: {BIN} -- build ndn-preface-contention first")

    CSV_DIR.mkdir(parents=True, exist_ok=True)
    PLOTS.mkdir(parents=True, exist_ok=True)

    rows = []
    for arm in ARMS:
        for seed in SEEDS:
            outdir = run_arm(arm, seed)
            row = summarize(arm, seed, outdir)
            rows.append(row)
            print(f"[{arm} seed={seed}] issued={row['issued']} delivered={row['delivered']} "
                 f"sat={row['sat']:.3f} eN/eR={row['measured_eN_over_eR']}")

    per_seed = pd.DataFrame(rows)
    per_seed.to_csv(CSV_DIR / "contention_comparison_per_seed.csv", index=False)

    metrics = ["issued", "delivered", "sat", "mean_delay_s", "probes_issued",
              "probes_per_served", "wasted_probe_fraction", "total_router_energy_j",
              "router_only_energy_j", "measured_eN_over_eR"]
    agg = per_seed.groupby("arm")[metrics].agg(["mean", "std"])
    agg.columns = [f"{m}_{stat}" for m, stat in agg.columns]
    agg = agg.reindex(ARMS).reset_index()
    agg.to_csv(CSV_DIR / "contention_comparison.csv", index=False)

    print(f"\n{len(SEEDS)} seeds/arm -- per-arm mean +/- std:\n")
    print(agg.to_string(index=False))

    n = len(SEEDS)
    print(f"\nCAVEAT: n={n} seeds/arm. Absolute delivered counts are still small per run "
          "(see contention_comparison_per_seed.csv) -- treat error bars below as indicative, "
          "not a formal significance test. See can-we-address-the-cozy-acorn.md's Verification "
          "step 3: the claim under test is whether the preface/fresh vs. best-route ordering "
          "*survives* contention.")

    def err(metric):
        return agg[f"{metric}_std"].fillna(0.0)

    fig, axs = plt.subplots(1, 4, figsize=(19, 4))
    colors = [ARM_COLORS[a] for a in agg["arm"]]

    axs[0].bar(agg["arm"], agg["sat_mean"], yerr=err("sat"), capsize=4, color=colors)
    axs[0].set_ylabel("SAT (delivered/issued)")

    axs[1].bar(agg["arm"], agg["wasted_probe_fraction_mean"], yerr=err("wasted_probe_fraction"),
              capsize=4, color=colors)
    axs[1].set_ylabel("Wasted-probe fraction\n(best-route: n/a, no probe concept)")

    axs[2].bar(agg["arm"], agg["router_only_energy_j_mean"], yerr=err("router_only_energy_j"),
              capsize=4, color=colors)
    axs[2].set_ylabel("Router radio energy (J)")

    axs[3].bar(agg["arm"], agg["measured_eN_over_eR_mean"], yerr=err("measured_eN_over_eR"),
              capsize=4, color=colors)
    axs[3].set_ylabel("Measured e^N / e^R")
    axs[3].axhline(1.0, color="gray", linestyle="--", linewidth=1)

    for ax in axs:
        ax.grid(True, axis="y", alpha=0.3)
    fig.suptitle(f"PreFACE lr-wpan contention run: PreFACE vs. FRESH vs. NFD BestRoute\n"
                f"(n={n} seeds/arm, error bars = std across seeds -- preliminary, see caveat)")
    fig.tight_layout()
    fig.savefig(PLOTS / "contention_comparison.png", dpi=150)
    plt.close(fig)

    # Per-seed SAT scatter, so the spread behind the bars above is visible directly
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for arm in ARMS:
        sub = per_seed[per_seed["arm"] == arm]
        ax.scatter([arm] * len(sub), sub["sat"], color=ARM_COLORS[arm], alpha=0.8, zorder=3)
    ax.set_ylabel("SAT (delivered/issued)")
    ax.set_title(f"Per-seed SAT, n={n} seeds/arm (points) vs. mean (bars in main plot)")
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(PLOTS / "contention_sat_per_seed.png", dpi=150)
    plt.close(fig)

    print("\nSee results/csv/contention_comparison*.csv and results/plots/contention_*.png")


if __name__ == "__main__":
    main()
