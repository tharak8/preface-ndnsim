"""R18 -- fill the gaps in the swept grids.

The energy axis was swept at B in {1,2,3,4,5,7,10} and the capacity axis at
K in {1,2,5,10,15,20,30,50}, so the plotted curves carry no markers at B=6,8,9
or K=40. This adds exactly those points to every file on those two axes, using
each file's own protocol:

  * E5 sweeps (2026_1forwarding_{SAT,HR,RToF}_{energy,cache}.csv): lambda fixed
    at the baseline calibration, sliced_world, 10 seeds, four policy series,
    and both analytical overlays (period model in Y_*_analytical, the earlier
    episode model in Y_*_analytical_episode).
  * matched-energy capacity sweeps (R11): lambda recalibrated per point.
  * retention comparisons (R5/R15): lambda recalibrated per rule per point.
  * turnover (P3): instrumented admission/eviction/expiry counting.
  * freshness_reuse is derived from the capacity CSVs and is rebuilt.

Rows are inserted in sorted order so the files stay monotone in x.
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

from preface.analytical import analytical_prediction_corrected, analytical_prediction_period
from preface.config import forwarding_suite
from preface.engine import (FRESH, LA, LEARNED, ORACLE, SimState, expire_cache,
                          forward_step_core, route_arrivals, run_simulation)
from preface.world import make_world

from .common import N_SEEDS_DEFAULT, series_dual, sliced_world
from .common_rev import agg, calibrate_parallel, run_many

DATA = Path("data")
N_SEEDS = N_SEEDS_DEFAULT
TARGET_ENERGY = 2.0

# E5's baseline calibration, held fixed across its sweeps (run_e5's own output)
LAM_PROPOSED, LAM_FRESH, LAM_LEARNED = 1.5930, 12.2131, 0.7019

NEW_BUDGETS = [6, 8, 9]
NEW_CAPACITY = [40]
RECOMPUTE_ALL = False  # set by the caller for the turnover column
METRICS = [("SAT", "SAT"), ("HR", "HR"), ("J_norm", "RToF")]


def read(path):
    rows = list(csv.reader(open(path)))
    return rows[0], rows[1:]


def write(path, header, rows, xcol=0):
    rows = sorted(rows, key=lambda r: float(r[xcol]))
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  {path.name}: {len(rows)} rows", flush=True)


def e5_point(cfg_v, world):
    """One sweep point under E5's protocol: four series plus both overlays."""
    specs = {
        "proposed": (cfg_v.with_(LAM=LAM_PROPOSED), ORACLE),
        "fresh": (cfg_v.with_(LAM=LAM_FRESH), FRESH),
        "la": (cfg_v, LA),
        "learned": (cfg_v.with_(LAM=LAM_LEARNED, EXPLORE="epsilon"), LEARNED),
    }
    sim = {}
    for name, (cfg_p, spec) in specs.items():
        runs = [run_simulation(cfg_p, world, spec, seed=s) for s in range(N_SEEDS)]
        sim[name] = {k: series_dual(runs, k) for k in ("SAT", "HR", "J_norm")}
    ana, ana_ep = {}, {}
    for name, use_rho in (("proposed", True), ("fresh", False)):
        lam = LAM_PROPOSED if name == "proposed" else LAM_FRESH
        s_p, j_p, h_p = analytical_prediction_period(cfg_v, world, use_rho, lam)
        s_e, j_e, h_e = analytical_prediction_corrected(cfg_v, world, use_rho, lam)
        ana[name] = {"SAT": s_p, "HR": h_p, "J_norm": j_p}
        ana_ep[name] = {"SAT": s_e, "HR": h_e, "J_norm": j_e}
    return sim, ana, ana_ep


def fill_e5_axis(axis, field, values, xname):
    base = forwarding_suite()
    print(f"E5 {axis} axis, adding {values}", flush=True)
    computed = {}
    for v in values:
        cfg_v = base.with_(**{field: v})
        computed[v] = e5_point(cfg_v, sliced_world(cfg_v))
        print(f"  {field}={v} done", flush=True)

    for key, fname in METRICS:
        path = DATA / f"2026_1forwarding_{fname}_{axis}.csv"
        header, rows = read(path)
        have = {float(r[0]) for r in rows}
        for v in values:
            if float(v) in have:
                continue
            sim, ana, ana_ep = computed[v]
            row = [v]
            for name in ("proposed", "fresh", "la"):
                row += [f"{x:.17g}" for x in sim[name][key]]
            row += [f"{ana['proposed'][key]:.17g}", f"{ana['fresh'][key]:.17g}"]
            row += [f"{x:.17g}" for x in sim["learned"][key]]
            row += [f"{ana_ep['proposed'][key]:.17g}", f"{ana_ep['fresh'][key]:.17g}"]
            assert len(row) == len(header), (len(row), len(header), header)
            rows.append(row)
        write(path, header, rows)


def fill_matched_capacity(values):
    print(f"matched-energy capacity, adding {values}", flush=True)
    cfg0 = forwarding_suite()
    world = make_world(cfg0, np.random.default_rng(0))
    for rule, suffix in (("lru", ""), ("lu", "_lu")):
        results = {}
        for K in values:
            cfg = cfg0.with_(C_H=K, RETENTION=rule)
            out = {}
            for name, pol in (("proposed", ORACLE), ("fresh", FRESH), ("la", LA)):
                lam = cfg.LAM if pol is LA else calibrate_parallel(cfg, world, pol, TARGET_ENERGY)
                runs = run_many([(cfg.with_(LAM=lam), world, pol, s) for s in range(N_SEEDS)])
                out[name] = {k: agg([r[k] for r in runs]) for k, _ in METRICS}
            results[K] = out
            print(f"  {rule} K={K} done", flush=True)
        for key, fname in METRICS:
            path = DATA / f"2026_1forwarding_{fname}_cache_matched{suffix}.csv"
            header, rows = read(path)
            have = {float(r[0]) for r in rows}
            for K in values:
                if float(K) in have:
                    continue
                row = [K]
                for name in ("proposed", "fresh", "la"):
                    row += [f"{x:.17g}" for x in results[K][name][key]]
                rows.append(row)
            write(path, header, rows)


def fill_retention(values):
    print(f"retention comparisons, adding {values}", flush=True)
    cfg0 = forwarding_suite()
    world = make_world(cfg0, np.random.default_rng(0))
    for fname, rules in (("2026_1forwarding_retention_cache.csv", ["lru", "lu", "calu", "lfu"]),
                         ("2026_1forwarding_retention_cache5.csv", ["lru", "lu", "calu", "lfu", "luf"])):
        path = DATA / fname
        header, rows = read(path)
        have = {float(r[0]) for r in rows}
        for K in values:
            if float(K) in have:
                continue
            row = [K]
            for rule in rules:
                cfg = cfg0.with_(C_H=K, RETENTION=rule)
                lam = calibrate_parallel(cfg, world, ORACLE, TARGET_ENERGY)
                runs = run_many([(cfg.with_(LAM=lam), world, ORACLE, s) for s in range(N_SEEDS)])
                hr, sat = agg([r["HR"] for r in runs]), agg([r["SAT"] for r in runs])
                j = agg([r["J_norm"] for r in runs])
                if fname.endswith("cache5.csv"):
                    row += [f"{x:.17g}" for x in hr] + [f"{x:.17g}" for x in sat] + [f"{lam:.17g}"]
                else:
                    row += ([f"{x:.17g}" for x in hr] + [f"{x:.17g}" for x in sat]
                            + [f"{x:.17g}" for x in j] + [f"{lam:.17g}"])
            assert len(row) == len(header), (fname, len(row), len(header))
            rows.append(row)
            print(f"  {fname} K={K} done", flush=True)
        write(path, header, rows)


def fill_turnover(values):
    """P3's instrumented run: admissions/evictions/expiries by diffing the
    resident set around each phase, exactly as run_p3_turnover does."""
    print(f"turnover, adding {values}", flush=True)
    cfg0 = forwarding_suite()
    path = DATA / "2026_1forwarding_turnover.csv"
    header, rows = read(path)
    # recompute every capacity, not only the new one: the file's
    # Y_analytical_error column predates the period-renewal re-derivation, so
    # leaving the old rows would mix two models in one column.
    have = set() if RECOMPUTE_ALL else {float(r[0]) for r in rows}
    if RECOMPUTE_ALL:
        values = sorted({float(r[0]) for r in rows} | set(values))
        rows = []
    for K in values:
        if float(K) in have:
            continue
        K = int(K)
        cfg = cfg0.with_(C_H=K, LAM=LAM_PROPOSED)
        world = make_world(cfg, np.random.default_rng(0))
        ev, res, sats = [], [], []
        for seed in range(N_SEEDS):
            # exactly run_p3_turnover.instrumented_run: evictions are counted
            # around the forwarding step only, and freshness expiries are
            # counted separately, so a cache large enough never to evict
            # reports zero however often copies age out.
            rng_a = np.random.default_rng(seed)
            rng_n = np.random.default_rng(seed + 1)
            st = SimState.new(cfg.N)
            admission_slot, residencies, evictions = {}, [], 0
            for t in range(cfg.T_SLOTS):
                route_arrivals(t, cfg, world, st, rng_a)
                before = set(st.cache_born)
                forward_step_core(t, cfg, world, st, rho_arr=world.RHO, n_arr=world.N_LINK,
                                  d0_fn=lambda c: world.D_TRUE[c], use_rho_weight=True,
                                  explore="none", rng_net=rng_n)
                after_admit = set(st.cache_born)
                for c in before - after_admit:
                    evictions += 1
                    if c in admission_slot:
                        residencies.append(t - admission_slot.pop(c))
                for c in after_admit - before:
                    admission_slot[c] = t
                expire_cache(t, cfg, st)
                after_expire = set(st.cache_born)
                for c in after_admit - after_expire:
                    if c in admission_slot:
                        residencies.append(t - admission_slot.pop(c))
            ev.append(evictions / (cfg.T_SLOTS / cfg.T_D))
            res.append(float(np.mean(residencies)) if residencies else float(cfg.T_D))
            sats.append(st.served / st.issued)
        sat_sim = float(np.mean(sats))
        sat_ana, _, _ = analytical_prediction_period(cfg, world, True, LAM_PROPOSED)
        rows.append([K, f"{np.mean(ev):.17g}", f"{np.mean(res):.17g}",
                     f"{abs(sat_ana - sat_sim):.17g}"])
        print(f"  K={K}: evictions/lifetime={np.mean(ev):.2f} residency={np.mean(res):.2f}", flush=True)
    write(path, header, rows)


def rebuild_freshness_reuse():
    sat = {r[0]: r for r in read(DATA / "2026_1forwarding_SAT_cache.csv")[1]}
    rtof = {r[0]: r for r in read(DATA / "2026_1forwarding_RToF_cache.csv")[1]}
    hr = {r[0]: r for r in read(DATA / "2026_1forwarding_HR_cache.csv")[1]}
    rows = []
    for k in sorted(sat, key=float):
        row = [hr[k][1]]
        for i, _ in enumerate(("proposed", "fresh", "la")):
            row.append(float(rtof[k][1 + 3 * i]) / float(sat[k][1 + 3 * i]))
        rows.append(row)
    write(DATA / "2026_1forwarding_freshness_reuse.csv",
          ["X_HR", "Y_proposed", "Y_fresh", "Y_la"], rows)


def main():
    fill_e5_axis("energy", "B", NEW_BUDGETS, "energy_budget")
    fill_e5_axis("cache", "C_H", NEW_CAPACITY, "cache_capacity")
    fill_matched_capacity(NEW_CAPACITY)
    fill_retention(NEW_CAPACITY)
    fill_turnover(NEW_CAPACITY)
    rebuild_freshness_reuse()
    print("\nregenerate the manuscript's inlined data with tools/inline_data.py", flush=True)


if __name__ == "__main__":
    main()
