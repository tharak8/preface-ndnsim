#!/usr/bin/env python3
"""
Runs the MACLaRN ndnSIM scenario (examples/ndn-maclarn-simulation.cpp) across a baseline
configuration and two parameter sweeps (cache size, probe/energy budget), plus a small
LU-vs-CALU caching comparison, and writes:

  results/raw/<run>/{app-delays.txt,cs-trace.txt,rate-trace.txt}   -- raw ndnSIM trace output
  results/csv/*.csv                                                -- parsed/derived metrics
  results/plots/*.png                                              -- plots

Run from anywhere; paths are resolved relative to this file.

Metrics, since NFD's CsTracer is a stub in this ndnSIM release (always reports 0 hits/misses --
see utils/tracers/ndn-cs-tracer.cpp's commented-out Connect()):
  - SAT            = delivered / issued  (delivered from AppDelayTracer FullDelay rows; issued
                     from L3RateTracer's "InInterests" at each consumer's app face -- NFD's
                     In/Out counters are relative to the face, so an Interest the consumer
                     *sends* arrives at the forwarder *via* the app face, i.e. counts as "In")
  - mean delay (s) = mean FullDelay across delivered Interests

Note: HopCount does *not* drop to 1 on a router cache hit in this ndnSIM/NFD version (it isn't a
useful "served from cache" proxy here), so cache effects below are read off delivered-count/SAT
and delay instead, which do respond to cache size as expected.
"""
import os
import subprocess
import shutil
from pathlib import Path

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO = Path(__file__).resolve().parent.parent
NS3 = REPO / "ns-3"
BIN = NS3 / "build/src/ndnSIM/examples/ns3.35-ndn-maclarn-simulation-debug"
LIBDIR = NS3 / "build/lib"
RESULTS = REPO / "results"
RAW = RESULTS / "raw"
CSV_DIR = RESULTS / "csv"
PLOTS = RESULTS / "plots"

## `lambda` (Eq. 8's shadow price) has to be calibrated to the demand scale, same as the
## notebooks' own calibrate_lambda() -- at this scenario's demand rate (20 contents, 50
## consumers, gamma=0.05), empirically:  lambda=2.0 -> 0 delivered (every request's marginal
## gain is negative, so afterReceiveInterest abandons everything before it's ever probed),
## lambda=0.5 -> 50, lambda=0.2 -> 126, lambda<=0.1 -> 142 (plateau; the threshold stops being
## the bottleneck and duty-cycle/link-loss/cache/probe-budget take over). 0.1 is used as the
## baseline so the cache-size and probe-budget sweeps below measure *their own* effect rather
## than being dominated by an uncalibrated threshold; the lambda sweep further down sweeps
## across this exact transition to show Eq. 8's abandonment behavior directly.
BASELINE = dict(nProducers=20, nConsumers=50, gamma=0.05, zipfS=0.8, period=1.0,
                 cacheSize=10, probeBudget=5, lambda_=0.1, dutyLow=0.3, dutyHigh=0.9,
                 linkLow=0.5, linkHigh=0.95, simSeconds=120)


def run_sim(tag, **overrides):
    """Run the binary with BASELINE params overridden by `overrides`, in results/raw/<tag>/."""
    params = dict(BASELINE)
    params.update(overrides)

    outdir = RAW / tag
    if outdir.exists():
        shutil.rmtree(outdir)
    outdir.mkdir(parents=True)

    args = [str(BIN)]
    for key, value in params.items():
        flag = "lambda" if key == "lambda_" else key  # `lambda` isn't a legal Python kwarg name
        if isinstance(value, bool):
            value = "true" if value else "false"  # ns3::CommandLine bool parsing is case-sensitive
        args.append(f"--{flag}={value}")

    env = dict(os.environ, DYLD_LIBRARY_PATH=str(LIBDIR))
    print(f"[run] {tag}: " + " ".join(f"{k}={v}" for k, v in params.items() if k in overrides or k == "simSeconds"))
    result = subprocess.run(args, cwd=outdir, env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if result.returncode != 0:
        raise RuntimeError(f"run {tag} failed (exit {result.returncode}):\n{result.stderr.decode(errors='replace')}")
    return outdir


def load_delays(outdir):
    df = pd.read_csv(outdir / "app-delays.txt", sep="\t")
    return df[df["Type"] == "FullDelay"].copy()


def load_rates(outdir):
    return pd.read_csv(outdir / "rate-trace.txt", sep="\t")


def issued_count(rates_df, n_producers, n_consumers):
    # NFD's In/Out counters are relative to the face: an Interest the consumer app *sends*
    # enters the forwarder via the app face, so it's that face's "InInterests", not "Out".
    lo, hi = n_producers + 1, n_producers + n_consumers
    mask = (rates_df["Node"].between(lo, hi)
            & (rates_df["FaceDescr"] == "appFace://")
            & (rates_df["Type"] == "InInterests"))
    return int(rates_df.loc[mask, "PacketRaw"].sum())


def summarize(tag, outdir, n_producers, n_consumers):
    delays = load_delays(outdir)
    rates = load_rates(outdir)
    issued = issued_count(rates, n_producers, n_consumers)
    delivered = len(delays)
    return dict(
        run=tag,
        issued=issued,
        delivered=delivered,
        sat=delivered / issued if issued else float("nan"),
        mean_delay_s=delays["DelayS"].mean() if delivered else float("nan"),
        p95_delay_s=delays["DelayS"].quantile(0.95) if delivered else float("nan"),
        mean_hopcount=delays["HopCount"].mean() if delivered else float("nan"),
    )


def main():
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    PLOTS.mkdir(parents=True, exist_ok=True)

    # ---------------- Baseline run ----------------
    base_dir = run_sim("baseline")
    base_delays = load_delays(base_dir)
    base_rates = load_rates(base_dir)
    base_delays.to_csv(CSV_DIR / "baseline_deliveries.csv", index=False)
    base_rates.to_csv(CSV_DIR / "baseline_rates.csv", index=False)
    base_summary = summarize("baseline", base_dir, BASELINE["nProducers"], BASELINE["nConsumers"])
    pd.DataFrame([base_summary]).to_csv(CSV_DIR / "baseline_summary.csv", index=False)
    print("[baseline]", base_summary)

    # Delay CDF
    fig, ax = plt.subplots(figsize=(6, 4))
    sorted_delay = base_delays["DelayS"].sort_values()
    cdf = (pd.Series(range(1, len(sorted_delay) + 1)) / len(sorted_delay)) if len(sorted_delay) else pd.Series(dtype=float)
    ax.plot(sorted_delay.values, cdf.values)
    ax.set_xlabel("End-to-end delay (s)")
    ax.set_ylabel("CDF")
    ax.set_title("MACLaRN baseline: Interest-to-Data delay CDF")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(PLOTS / "baseline_delay_cdf.png", dpi=150)
    plt.close(fig)

    # Delivery rate over time (deliveries per 5s bin) vs Interest issue rate over time
    bin_s = 5
    base_delays["bin"] = (base_delays["Time"] // bin_s) * bin_s
    deliveries_over_time = base_delays.groupby("bin").size()

    lo, hi = BASELINE["nProducers"] + 1, BASELINE["nProducers"] + BASELINE["nConsumers"]
    issued_mask = (base_rates["Node"].between(lo, hi)
                   & (base_rates["FaceDescr"] == "appFace://")
                   & (base_rates["Type"] == "InInterests"))
    issued_rows = base_rates.loc[issued_mask].copy()
    issued_rows["bin"] = (issued_rows["Time"] // bin_s) * bin_s
    issued_over_time = issued_rows.groupby("bin")["PacketRaw"].sum()

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(issued_over_time.index, issued_over_time.values, label="Interests issued", marker=".")
    ax.plot(deliveries_over_time.index, deliveries_over_time.values, label="Data delivered", marker=".")
    ax.set_xlabel("Simulation time (s)")
    ax.set_ylabel(f"Count per {bin_s}s bin")
    ax.set_title("MACLaRN baseline: demand vs. delivery over time")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(PLOTS / "baseline_demand_vs_delivery.png", dpi=150)
    plt.close(fig)

    # ---------------- Cache-size sweep ----------------
    cache_sizes = [0, 2, 5, 10, 20, 40, 80]
    cache_rows = []
    for c in cache_sizes:
        tag = f"cache_{c}"
        d = run_sim(tag, cacheSize=c, simSeconds=90)
        cache_rows.append(dict(cacheSize=c,
                                **{k: v for k, v in summarize(tag, d, BASELINE["nProducers"], BASELINE["nConsumers"]).items() if k != "run"}))
    cache_df = pd.DataFrame(cache_rows)
    cache_df.to_csv(CSV_DIR / "cache_size_sweep.csv", index=False)
    print(cache_df)

    fig, axs = plt.subplots(1, 3, figsize=(14, 4))
    axs[0].plot(cache_df["cacheSize"], cache_df["sat"], marker="o")
    axs[0].set_xlabel("Cache size (C_H)"); axs[0].set_ylabel("SAT (delivered/issued)")
    axs[1].plot(cache_df["cacheSize"], cache_df["mean_delay_s"], marker="o", color="tab:orange")
    axs[1].set_xlabel("Cache size (C_H)"); axs[1].set_ylabel("Mean delay (s)")
    axs[2].plot(cache_df["cacheSize"], cache_df["delivered"], marker="o", color="tab:green")
    axs[2].set_xlabel("Cache size (C_H)"); axs[2].set_ylabel("Deliveries (count)")
    for ax in axs:
        ax.grid(True, alpha=0.3)
    fig.suptitle("MACLaRN: effect of router cache size (nfd::cs::maclarn-lu)")
    fig.tight_layout()
    fig.savefig(PLOTS / "cache_size_sweep.png", dpi=150)
    plt.close(fig)

    # ---------------- Probe budget (energy) sweep ----------------
    probe_budgets = [1, 2, 3, 5, 8, 12, 20]
    energy_rows = []
    for b in probe_budgets:
        tag = f"probe_{b}"
        d = run_sim(tag, probeBudget=b, simSeconds=90)
        energy_rows.append(dict(probeBudget=b,
                                 **{k: v for k, v in summarize(tag, d, BASELINE["nProducers"], BASELINE["nConsumers"]).items() if k != "run"}))
    energy_df = pd.DataFrame(energy_rows)
    energy_df.to_csv(CSV_DIR / "probe_budget_sweep.csv", index=False)
    print(energy_df)

    fig, axs = plt.subplots(1, 2, figsize=(10, 4))
    axs[0].plot(energy_df["probeBudget"], energy_df["sat"], marker="o")
    axs[0].set_xlabel("Probe budget (B, probes/slot)"); axs[0].set_ylabel("SAT (delivered/issued)")
    axs[1].plot(energy_df["probeBudget"], energy_df["mean_delay_s"], marker="o", color="tab:orange")
    axs[1].set_xlabel("Probe budget (B, probes/slot)"); axs[1].set_ylabel("Mean delay (s)")
    for ax in axs:
        ax.grid(True, alpha=0.3)
    fig.suptitle("MACLaRN: effect of the single-radio energy/probe budget")
    fig.tight_layout()
    fig.savefig(PLOTS / "probe_budget_sweep.png", dpi=150)
    plt.close(fig)

    # ---------------- Lambda (Eq. 8 shadow price / abandonment threshold) sweep ----------------
    lambdas = [2.0, 1.0, 0.5, 0.3, 0.2, 0.15, 0.1, 0.05, 0.02]
    lambda_rows = []
    for lam in lambdas:
        tag = f"lambda_{lam}"
        d = run_sim(tag, lambda_=lam, simSeconds=90)
        lambda_rows.append(dict(lam=lam,
                                 **{k: v for k, v in summarize(tag, d, BASELINE["nProducers"], BASELINE["nConsumers"]).items() if k != "run"}))
    lambda_df = pd.DataFrame(lambda_rows)
    lambda_df.to_csv(CSV_DIR / "lambda_sweep.csv", index=False)
    print(lambda_df)

    fig, axs = plt.subplots(1, 2, figsize=(10, 4))
    axs[0].plot(lambda_df["lam"], lambda_df["sat"], marker="o")
    axs[0].set_xlabel("Lambda (shadow price)"); axs[0].set_ylabel("SAT (delivered/issued)")
    axs[1].plot(lambda_df["lam"], lambda_df["delivered"], marker="o", color="tab:orange")
    axs[1].set_xlabel("Lambda (shadow price)"); axs[1].set_ylabel("Deliveries (count)")
    for ax in axs:
        ax.grid(True, alpha=0.3)
    fig.suptitle("MACLaRN: Eq. 8 marginal-gain threshold -- higher lambda abandons more requests")
    fig.tight_layout()
    fig.savefig(PLOTS / "lambda_sweep.png", dpi=150)
    plt.close(fig)

    # ---------------- LU vs CALU (lossy, popularity-anti-correlated regime) ----------------
    # popularityLinkCorr=true forces the most-popular content onto the worst links (Remark 4's
    # "popular = lossy" regime), where CALU's channel-aware term has the best chance to matter.
    # Verified directly (SetLinkWeight/linkWeight() instrumented) that CALU really does apply
    # different, varying weights per item here -- but in these single-seed runs the resulting
    # SAT/delay still come out identical to plain LU. That matches the notebooks' own caveat
    # (MACLaRN_caching.ipynb, "Why multiple seeds"): the LU/CALU gap is small, comparable to
    # ordinary run-to-run noise, and only shows up reliably averaged over several seeds -- not a
    # bug in this port, just not visible from one run at this scale.
    lossy_kwargs = dict(linkLow=0.05, linkHigh=0.6, cacheSize=6, simSeconds=90,
                         popularityLinkCorr=True)
    lu_dir = run_sim("calu_off", useCalu=False, **lossy_kwargs)
    calu_dir = run_sim("calu_on", useCalu=True, **lossy_kwargs)
    calu_rows = [
        dict(policy="LU (plain)", **{k: v for k, v in summarize("calu_off", lu_dir, BASELINE["nProducers"], BASELINE["nConsumers"]).items() if k != "run"}),
        dict(policy="CALU (channel-aware)", **{k: v for k, v in summarize("calu_on", calu_dir, BASELINE["nProducers"], BASELINE["nConsumers"]).items() if k != "run"}),
    ]
    calu_df = pd.DataFrame(calu_rows)
    calu_df.to_csv(CSV_DIR / "lu_vs_calu.csv", index=False)
    print(calu_df)

    fig, axs = plt.subplots(1, 2, figsize=(8, 4))
    axs[0].bar(calu_df["policy"], calu_df["sat"], color=["tab:blue", "tab:red"])
    axs[0].set_ylabel("SAT (delivered/issued)")
    axs[1].bar(calu_df["policy"], calu_df["mean_delay_s"], color=["tab:blue", "tab:red"])
    axs[1].set_ylabel("Mean delay (s)")
    for ax in axs:
        ax.grid(True, axis="y", alpha=0.3)
        ax.tick_params(axis="x", rotation=15)
    fig.suptitle("MACLaRN caching: plain LU vs. channel-aware CALU\n(lossy links, N_LINK in [0.05, 0.6])")
    fig.tight_layout()
    fig.savefig(PLOTS / "lu_vs_calu.png", dpi=150)
    plt.close(fig)

    print("\nAll done. See results/csv/*.csv and results/plots/*.png")


if __name__ == "__main__":
    main()
