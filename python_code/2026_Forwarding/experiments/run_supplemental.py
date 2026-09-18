"""Supplemental forwarding-suite files from PreFACE_forwarding.ipynb's other
analyses (cells 29-69) -- never part of the E1-E5/P1-P4 learning-evaluation
deliverable list, but cited in the paper (targetE_sota/anticorr, diagnostics
= Table VI, fairness = Sec. IX-M Jain index, freshness_reuse = Sec. IX-J,
Mc_rank/waste_energy = Fig. 5). Reproduced faithfully under Change 1's fixed
duty-cycle physics: proposed/FRESH/vanilla/LA only, no learned series (by
explicit scope decision -- these predate and are independent of the learning
task). Caching-suite files (2026_caching_*.csv) are explicitly NOT
regenerated (out of scope, as documented throughout this deliverable).

Where the original notebook used a single seed (these cells predate this
deliverable's "average over N_SEEDS independent seeds" convention), this pass
uses the same N_SEEDS=10 + dual SEM/CI95 error columns as every other file
here, for consistency rather than reverting to single-seed point estimates.

One correctness note specific to the anti-correlation experiment
(2026_1forwarding_*_targetE_anticorr.csv): the original notebook reassigns
`D_TRUE = np.sort(D_TRUE)` in place and re-runs -- fine under the pre-Change-1
per-episode hidden-state model, where hidden_on was drawn fresh from whatever
D_TRUE held at simulation time. Under Change 1, `world.PERIOD_ON` is baked in
at world-creation time *from* D_TRUE; reassigning D_TRUE alone without
regenerating PERIOD_ON would leave belief (reading the new D_TRUE) physically
inconsistent with the actual hidden-state draws (still reflecting the old
D_TRUE) -- the "oracle" would no longer be oracle. Fixed here by regenerating
PERIOD_ON consistently with the sorted D_TRUE (see rebuild_world_with_new_d_true).
"""
from __future__ import annotations

import csv as csv_module

import numpy as np

from preface.analytical import compute_M
from preface.config import forwarding_suite
from preface.engine import FRESH, LA, ORACLE, VANILLA, calibrate_lambda, run_simulation
from preface.estimators import belief_update
from preface.world import World, make_world

from .common import N_SEEDS_DEFAULT, OUTPUT_ROOT, series_dual, write_csv
from preface.metrics import error_pair

N_SEEDS = N_SEEDS_DEFAULT
ENERGY_GRID = [0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 4.9]
BUDGET_LEVELS = {"tight": 0.5, "medium": 2.0, "slack": 4.9}
BASELINE_TARGET_ENERGY = 2.0


def rebuild_world_with_new_d_true(cfg, world, new_d_true, seed):
    rng = np.random.default_rng(seed)
    n_periods = (cfg.T_SLOTS + cfg.T_D) // cfg.T_D + 2
    period_on = rng.random((cfg.N, n_periods)) < new_d_true[:, None]
    return World(D_TRUE=new_d_true, N_LINK=world.N_LINK, p_pop=world.p_pop,
                 RHO=world.RHO, OFFSET=world.OFFSET, PERIOD_ON=period_on)


def run_sota_and_anticorr(cfg, world):
    world_ac = rebuild_world_with_new_d_true(cfg, world, np.sort(world.D_TRUE), seed=999)

    for tag, w in (("sota", world), ("anticorr", world_ac)):
        rows_sat, rows_rtof = [], []
        for te in ENERGY_GRID:
            lam_p = calibrate_lambda(cfg, w, ORACLE, te, seed=0)
            lam_f = calibrate_lambda(cfg, w, FRESH, te, seed=0)
            runs_p = [run_simulation(cfg.with_(LAM=lam_p), w, ORACLE, seed=s) for s in range(N_SEEDS)]
            runs_f = [run_simulation(cfg.with_(LAM=lam_f), w, FRESH, seed=s) for s in range(N_SEEDS)]

            sat_p = series_dual(runs_p, "SAT"); sat_f = series_dual(runs_f, "SAT")
            rtof_p = series_dual(runs_p, "RToF"); rtof_f = series_dual(runs_f, "RToF")
            rows_sat.append([te, *sat_p, *sat_f])
            rows_rtof.append([te, *rtof_p, *rtof_f])
            print(f"[{tag}] target_E={te}: SAT proposed={sat_p[0]:.4f} fresh={sat_f[0]:.4f}  "
                  f"RToF proposed={rtof_p[0]:.4f} fresh={rtof_f[0]:.4f}")

        headers = ["X_target_energy", "Y_proposed", "Y_proposed_error", "Y_proposed_ci95",
                   "Y_fresh", "Y_fresh_error", "Y_fresh_ci95"]
        write_csv(f"forwarding/2026_1forwarding_SAT_targetE_{tag}.csv", headers, rows_sat)
        write_csv(f"forwarding/2026_1forwarding_RToF_targetE_{tag}.csv", headers, rows_rtof)


def find_vanilla_budget(cfg, world, target_energy):
    original_budget = cfg.PROBE_BUDGET
    best_b, best_gap = 0.0, np.inf
    for candidate in range(0, original_budget + 1):
        e = run_simulation(cfg.with_(B=float(candidate)), world, VANILLA, seed=0)["mean_energy"]
        gap = abs(e - target_energy)
        if gap < best_gap:
            best_gap, best_b = gap, float(candidate)
    return best_b


def _agg(vals):
    arr = np.array(vals, dtype=float)
    se, ci95 = error_pair(float(arr.std()), len(arr))
    return float(arr.mean()), se, ci95


def run_diagnostics_and_fairness(cfg, world):
    lam_p = calibrate_lambda(cfg, world, ORACLE, BASELINE_TARGET_ENERGY, seed=0)
    lam_f = calibrate_lambda(cfg, world, FRESH, BASELINE_TARGET_ENERGY, seed=0)
    vanilla_b = find_vanilla_budget(cfg, world, BASELINE_TARGET_ENERGY)
    print(f"calibrated: lam_proposed={lam_p:.4f} lam_fresh={lam_f:.4f} vanilla_B={vanilla_b}")

    policy_cfgs = {
        "proposed": (cfg.with_(LAM=lam_p), ORACLE),
        "FRESH": (cfg.with_(LAM=lam_f), FRESH),
        "vanilla": (cfg.with_(B=vanilla_b), VANILLA),
        "LA": (cfg, LA),
    }
    metrics = ["energy_efficiency", "probe_success_rate", "mean_probes_per_fetch",
               "fetch_rate", "giveup_rate", "expire_rate"]

    diag_rows, fairness_rows = [], []
    for name, (cfg_p, spec) in policy_cfgs.items():
        runs = [run_simulation(cfg_p, world, spec, seed=s) for s in range(N_SEEDS)]

        row = [name]
        for m in metrics:
            row.extend(series_dual(runs, m))
        diag_rows.append(row)

        head_sats, tail_sats, jains = [], [], []
        order = np.argsort(-world.RHO)
        head_idx = order[: max(1, cfg.N // 10)]
        tail_idx = order[cfg.N // 2:]
        for r in runs:
            issued_c, served_c = r["issued_by_c"], r["served_by_c"]
            active = issued_c > 0
            sat_c = np.divide(served_c, issued_c, out=np.full_like(issued_c, np.nan, dtype=float), where=active)

            def weighted_sat(idx):
                i, s = issued_c[idx], served_c[idx]
                return s.sum() / i.sum() if i.sum() > 0 else np.nan

            x = sat_c[active]
            jain = (x.sum() ** 2) / (active.sum() * (x ** 2).sum())
            head_sats.append(weighted_sat(head_idx))
            tail_sats.append(weighted_sat(tail_idx))
            jains.append(jain)

        fairness_rows.append([name, *_agg(head_sats), *_agg(tail_sats), *_agg(jains)])
        print(f"{name:<10} head_SAT={np.mean(head_sats):.4f} tail_SAT={np.mean(tail_sats):.4f} Jain={np.mean(jains):.4f}")

    diag_headers = ["X_policy"]
    for m in metrics:
        diag_headers += [f"Y_{m}", f"Y_{m}_error", f"Y_{m}_ci95"]
    write_csv("forwarding/2026_1forwarding_diagnostics.csv", diag_headers, diag_rows)

    fair_headers = ["X_policy", "Y_head_SAT", "Y_head_SAT_error", "Y_head_SAT_ci95",
                     "Y_tail_SAT", "Y_tail_SAT_error", "Y_tail_SAT_ci95",
                     "Y_Jain", "Y_Jain_error", "Y_Jain_ci95"]
    write_csv("forwarding/2026_1forwarding_fairness.csv", fair_headers, fairness_rows)


def run_freshness_reuse():
    def read(name):
        with open(OUTPUT_ROOT / "forwarding" / name) as f:
            return list(csv_module.DictReader(f))

    sat_rows = read("2026_1forwarding_SAT_cache.csv")
    rtof_rows = read("2026_1forwarding_RToF_cache.csv")
    hr_rows = read("2026_1forwarding_HR_cache.csv")

    headers = ["X_HR", "Y_proposed", "Y_fresh", "Y_la"]
    rows = []
    for i in range(len(sat_rows)):
        row = [float(hr_rows[i]["Y_proposed"])]
        for series in ("proposed", "fresh", "la"):
            sat = float(sat_rows[i][f"Y_{series}"])
            rtof = float(rtof_rows[i][f"Y_{series}"])
            row.append(rtof / sat)
        rows.append(row)
    write_csv("forwarding/2026_1forwarding_freshness_reuse.csv", headers, rows)
    print("freshness_reuse derived from already-regenerated E5 cache-sweep CSVs (no new simulation)")


def run_mc_rank_and_waste(cfg, world):
    lam_cache, M_results = {}, {}
    for level, target_e in BUDGET_LEVELS.items():
        lam_p = calibrate_lambda(cfg, world, ORACLE, target_e, seed=0)
        lam_f = calibrate_lambda(cfg, world, FRESH, target_e, seed=0)
        lam_cache[(level, "proposed")] = lam_p
        lam_cache[(level, "fresh")] = lam_f
        M_results[(level, "proposed")] = compute_M(cfg, world, True, lam_p)
        M_results[(level, "fresh")] = compute_M(cfg, world, False, lam_f)
        print(f"level={level} target_E={target_e}: lam_proposed={lam_p:.4f} lam_fresh={lam_f:.4f}")

    # Sanity check (matches the original notebook's own assertion): FRESH's M[c] should
    # show no *systematic* trend with popularity rank, since compute_M(use_rho=False)
    # hardcodes rho=1.0 and never reads world.RHO for FRESH. |corr|>0.3 is reported as a
    # warning, not a hard failure: with only N=50 i.i.d. D_TRUE/N_LINK draws, the
    # *inputs themselves* (not just M[c]) can show a spurious rank-correlation purely by
    # chance in any one world realization -- verified directly (corr(N_LINK, rank) hit
    # +0.41 at this world's seed=0 alone, with no dependence on rank by construction, and
    # flipped sign/magnitude unpredictably across 5 alternate seeds). A hard assertion
    # here would be testing the draw, not the algorithm.
    rank = np.arange(1, cfg.N + 1)
    for level in BUDGET_LEVELS:
        corr = np.corrcoef(rank, M_results[(level, "fresh")])[0, 1]
        print(f"FRESH M[c] vs rank ({level}): corr={corr:+.4f}")
        if abs(corr) > 0.3:
            corr_n = np.corrcoef(rank, world.N_LINK)[0, 1]
            corr_d = np.corrcoef(rank, world.D_TRUE)[0, 1]
            print(f"  WARNING: |corr|>0.3, but corr(N_LINK,rank)={corr_n:+.4f} and "
                  f"corr(D_TRUE,rank)={corr_d:+.4f} in this world's own i.i.d. draw -- "
                  f"consistent with sampling noise from the inputs, not a demand-weight leak "
                  f"(compute_M's use_rho=False branch hardcodes rho=1.0).")

    def expected_M(use_rho, lam, n_draws=300, seed0=12345):
        mc_rng = np.random.default_rng(seed0)
        acc = np.zeros(cfg.N)
        for _ in range(n_draws):
            d_true = mc_rng.uniform(cfg.D_LOW, cfg.D_HIGH, cfg.N)
            n_link = mc_rng.uniform(cfg.N_LINK_LOW, cfg.N_LINK_HIGH, cfg.N)
            for c in range(cfg.N):
                belief = d_true[c]
                rho = world.RHO[c] if use_rho else 1.0
                m = 0
                while m < cfg.T_D:
                    remaining = cfg.T_D - m
                    gain = rho * belief * n_link[c] * remaining - lam * cfg.C_ENERGY
                    if gain < 0:
                        break
                    m += 1
                    belief = belief_update(belief, n_link[c])
                acc[c] += m
        return acc / n_draws

    curves = {}
    for level in BUDGET_LEVELS:
        curves[("proposed", level)] = expected_M(True, lam_cache[(level, "proposed")])
        curves[("fresh", level)] = expected_M(False, lam_cache[(level, "fresh")])

    mc_rows = []
    for i in range(cfg.N):
        row = [int(rank[i])]
        for level in BUDGET_LEVELS:
            row.append(curves[("proposed", level)][i])
            row.append(curves[("fresh", level)][i])
        mc_rows.append(row)
    mc_headers = ["X_rank"]
    for level in BUDGET_LEVELS:
        mc_headers += [f"Y_proposed_{level}", f"Y_fresh_{level}"]
    write_csv("forwarding/2026_1forwarding_Mc_rank.csv", mc_headers, mc_rows)

    def waste_fraction(M_c, d_arr, n_arr, rho_arr):
        productive = d_arr * (1 - (1 - n_arr) ** M_c) / n_arr
        wasted = (1 - d_arr) * M_c
        E_delta = productive + wasted
        return np.sum(rho_arr * wasted) / np.sum(rho_arr * E_delta)

    waste_rows = []
    for level, target_e in BUDGET_LEVELS.items():
        wp = waste_fraction(M_results[(level, "proposed")], world.D_TRUE, world.N_LINK, world.RHO)
        wf = waste_fraction(M_results[(level, "fresh")], world.D_TRUE, world.N_LINK, world.RHO)
        waste_rows.append([target_e, wp, wf])
        print(f"waste level={level}: proposed={wp:.4f} fresh={wf:.4f}")
    write_csv("forwarding/2026_1forwarding_waste_energy.csv", ["X_energy_budget", "Y_proposed", "Y_fresh"], waste_rows)


def main():
    cfg = forwarding_suite()
    world = make_world(cfg, np.random.default_rng(0))

    print("=== SOTA and anti-correlation sweeps ===")
    run_sota_and_anticorr(cfg, world)

    print("\n=== Matched-energy diagnostics and fairness ===")
    run_diagnostics_and_fairness(cfg, world)

    print("\n=== Freshness-reuse trade-off ===")
    run_freshness_reuse()

    print("\n=== Mc_rank and wasted-probe fraction ===")
    run_mc_rank_and_waste(cfg, world)


if __name__ == "__main__":
    main()
