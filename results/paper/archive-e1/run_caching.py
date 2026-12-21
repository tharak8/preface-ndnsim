"""fig:retention and fig:isolated -- the five retention rules on the caching suite.

Ports the protocol of experiments/run_r3{1,2,5}.py. Forwarding is held fixed (oracle PreFACE)
and only the Content Store rule changes, so the comparison is about retention alone. Crucially
the rules are compared **at matched realised energy**: a retention rule changes the hit rate,
which changes how many fetches the forwarder has to make, which changes energy -- so comparing
at a common lambda would let the rules sit at different energies and confound the two effects.
For each sweep point the target energy is what LU spends at lambda=0.005, and every rule's
lambda is then bisected to that target.

Four figures, three base configs (from the reference's own scripts):
  retention_matched  R_D unset, so a cached copy expires with the content lifetime (T_D)
  cap_long           R_D=200, link range [0.01,0.8], the capacity C_H swept
  link_sweep         R_D=200, C_H=6, the link-quality ceiling swept
  isolated_cap/link  as above but Zipf skew 0 -- uniform popularity, which is the control:
                     with no popularity to exploit, the popularity-aware rules should lose
                     their advantage, and a rule that still leads is exploiting something else.

    python3 run_caching.py --workers 50
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
from concurrent.futures import ProcessPoolExecutor, as_completed

from harness import OUT, run_sim

RULES = ["lru", "lfu", "cfpc", "pfc", "lu", "calu"]
# LU and CALU ranking by demand estimated from request counts as CFPC estimates it
# (--csRho=estimated), on the two capacity sweeps the paper's CFPC/PFC comparisons quote.
EST_RULES = ["lu_est", "calu_est"]
EST_FIGURES = ("retention_matched", "cap_long", "cap_long_op")


def rules_for(fig):
    return RULES + (EST_RULES if fig in EST_FIGURES else [])
SEEDS = list(range(1, 21))          # the reference's N_SEEDS = 20
TARGET_SEEDS = list(range(1, 21))
FIXED_LAM = 0.005                   # the reference's FIXED_LAM, used only to set the target
CAL_SLOTS = 4000
WORLD = 1

# caching_suite(): N=100, C=50, GAMMA=0.02, S=0.8, T_D=20, R_D=200, C_H=6, T_SLOTS=20000,
# D fixed at 0.5, and one transmission per minislot (B=1; the B=50 of the reference suite is
# archived in archive-b5/). The link draw is bimodal in [0.5, 0.95], the operating point chosen
# from the producers x channel grid of run_caching_explore.py (reported in the paper); the
# channel rows keep the reference's floor of 0.01 and sweep the ceiling.
BASE = dict(nProducers=100, nConsumers=50, gamma=0.02, zipfS=0.8, slotMs=10, tdSlots=20,
            rdSlots=200, nSlots=20000, cacheSize=6, probeBudget=1, radioCap=1, dutyLow=0.5, dutyHigh=0.5,
            linkLow=0.5, linkHigh=0.95, linkBimodal="true")

FIGURES = {
    # R_D unset -> a cached copy expires with the content lifetime
    "retention_matched": dict(xs=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
                              over=lambda x: dict(cacheSize=x, rdSlots=0)),
    "link_sweep": dict(xs=[0.05, 0.1, 0.2, 0.35, 0.5, 0.65, 0.8],
                       over=lambda x: dict(linkLow=0.01, linkHigh=x, cacheSize=6)),
    # where the link term matters: moderate skew, wide channel, long retention (chosen from
    # run_caching_skew.py's grid, which the paper reports)
    "skew_sweep": dict(xs=[0.0, 0.2, 0.4, 0.6, 0.8, 1.0],
                       over=lambda x: dict(zipfS=x, linkLow=0.01, linkHigh=0.8, cacheSize=6)),
    # row 1 of fig:retention: capacity at long retention on the wide channel, the regime of
    # tab:cachegrid's R_D=10T_D, [0.01,0.8] cell (which the paper reports in full)
    "cap_long": dict(xs=[1, 2, 3, 4, 6, 8, 10],
                     over=lambda x: dict(cacheSize=x, linkLow=0.01, linkHigh=0.8)),
    # the same capacity sweep on the operating point's channel, [0.5,0.95] (tab:cachegrid's
    # starred row), so fig:retention can plot the operating point beside the wide channel
    "cap_long_op": dict(xs=[1, 2, 3, 4, 6, 8, 10],
                        over=lambda x: dict(cacheSize=x)),
    "isolated_cap": dict(xs=[2, 3, 4, 5, 6, 8, 10],
                         over=lambda x: dict(cacheSize=x, zipfS=0.0)),
    "isolated_link": dict(xs=[0.05, 0.1, 0.2, 0.35, 0.5, 0.65, 0.8],
                          over=lambda x: dict(linkLow=0.01, linkHigh=x, cacheSize=6, zipfS=0.0)),
}

RUNS_CSV = OUT / "caching_runs.csv"
LAM_JSON = OUT / "caching_lambda.json"
KEYS = ["figure", "X", "rule", "seed", "lam", "rc", "wall_s", "issued", "served", "hits",
        "SAT", "HR", "J", "RToF", "energy_spent", "mean_delay_slots", "probes",
        "mean_energy_per_slot", "pit_detached_erases", "error"]


def flags(fig, x, rule, lam, seed, slots=None):
    f = dict(BASE)
    f.update(FIGURES[fig]["over"](x))
    f.update({"cachePolicy": rule.removesuffix("_est"), "lambda": lam, "worldSeed": WORLD,
              "trafficSeed": seed, "rngRun": seed, "demandWeighted": "true"})
    if rule.endswith("_est"):
        f["csRho"] = "estimated"
    if slots:
        f["nSlots"] = slots
    return f


def target_run(job):
    fig, x, seed, slots = job
    r = run_sim(flags(fig, x, "lu", FIXED_LAM, seed, slots))
    return (fig, x), r.get("mean_energy_per_slot", float("nan"))


def calibrate(job):
    """Bisect this rule's lambda to the point's target energy (reference: 24-30 iterations)."""
    fig, x, rule, target = job
    lo, hi = 0.0, 2.0
    for _ in range(16):
        mid = (lo + hi) / 2
        e = run_sim(flags(fig, x, rule, mid, 1, slots=CAL_SLOTS)).get("mean_energy_per_slot",
                                                                     float("nan"))
        if e != e:
            raise RuntimeError(f"{fig}/{x}/{rule}: calibration run failed")
        lo, hi = (mid, hi) if e > target else (lo, mid)
    lam = (lo + hi) / 2
    print(f"{fig} X={x} {rule}: target={target:.4f} -> lambda={lam:.5f}", flush=True)
    return f"{fig}:{x}:{rule}", lam


def run_one(job):
    fig, x, rule, seed, lam, slots = job
    row = dict(figure=fig, X=x, rule=rule, seed=seed, lam=round(lam, 6))
    row.update(run_sim(flags(fig, x, rule, lam, seed, slots)))
    print(f"[{fig} X={x} {rule} s{seed}] rc={row['rc']} SAT={row.get('SAT')}", flush=True)
    return row


def done_keys():
    if not RUNS_CSV.exists():
        return set()
    with open(RUNS_CSV) as f:
        return {(r["figure"], r["X"], r["rule"], r["seed"])
                for r in csv.DictReader(f) if r["rc"] == "0"}


def append(row):
    new = not RUNS_CSV.exists()
    with open(RUNS_CSV, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=KEYS, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerow(row)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=50)
    ap.add_argument("--figures", nargs="+", default=list(FIGURES))
    ap.add_argument("--nSlots", type=int, default=None,
                    help="override the horizon; for smoke-testing the pipeline only")
    a = ap.parse_args()

    state = json.loads(LAM_JSON.read_text()) if LAM_JSON.exists() else {}
    targets = state.get("targets", {})
    lams = state.get("lambdas", {})

    def save():
        LAM_JSON.write_text(json.dumps({"targets": targets, "lambdas": lams},
                                       indent=2, sort_keys=True))

    # 1. target energy per point: what LU spends at the reference's fixed lambda
    need = [(f, x, s, a.nSlots) for f in a.figures for x in FIGURES[f]["xs"] for s in TARGET_SEEDS
            if f"{f}:{x}" not in targets]
    if need:
        print(f"measuring {len(need)} target-energy runs")
        acc = {}
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            for key, e in pool.map(target_run, need):
                acc.setdefault(key, []).append(e)
        for (f, x), es in acc.items():
            targets[f"{f}:{x}"] = st.mean(v for v in es if v == v)
        save()

    # 2. lambda per (point, rule) at that target
    cal = [(f, x, rule, targets[f"{f}:{x}"]) for f in a.figures for x in FIGURES[f]["xs"]
           for rule in rules_for(f) if f"{f}:{x}:{rule}" not in lams]
    if cal:
        print(f"calibrating {len(cal)} lambdas")
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            for k, v in pool.map(calibrate, cal):
                lams[k] = v
                save()

    # 3. the sweep itself
    done = done_keys()
    jobs = [(f, x, rule, s, lams[f"{f}:{x}:{rule}"], a.nSlots)
            for f in a.figures for x in FIGURES[f]["xs"] for rule in rules_for(f) for s in SEEDS
            if (f, str(x), rule, str(s)) not in done]
    print(f"{len(jobs)} runs to do ({len(done)} already complete)")
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futs = [pool.submit(run_one, j) for j in jobs]
        for i, fu in enumerate(as_completed(futs), 1):
            append(fu.result())
            if i % 100 == 0:
                print(f"--- {i}/{len(jobs)}", flush=True)
    print(f"wrote {RUNS_CSV}")


if __name__ == "__main__":
    main()
