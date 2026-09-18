"""Emits sim_config.json: the forwarding/caching suite parameter blocks
(including the d_i/n_i ranges, which the task flagged as not currently
recorded anywhere in the notebooks -- confirmed against PreFACE_forwarding.ipynb
cell 3 and PreFACE_caching2.ipynb cell 2), plus seed counts, horizon, warm-up
policy, and the error-bar convention, for every new experiment in this
deliverable.
"""
from __future__ import annotations

import dataclasses
import json

from preface.config import caching_suite, forwarding_suite

from .common import N_SEEDS_DEFAULT, OUTPUT_ROOT


def main():
    fwd = forwarding_suite()
    cache = caching_suite()

    config = {
        "error_convention": (
            "CHANGED (audit finding, Change 4): the paper's Section IX-B describes reported error "
            "bars as 'standard errors' and combines gaps as e_c = sqrt(e_PA^2 + e_base^2) -- a "
            "standard-error rule. The pre-audit code's Y_*_error columns were actually 95% "
            "Student's-t CI half-widths instead (verified byte-for-byte against the original "
            "results/forwarding/2026_1forwarding_SAT_energy.csv and results/caching/2026_caching_SAT.csv "
            "before any new code was written) -- a related but numerically different quantity, "
            "larger by the t-critical-value factor (t_crit(df=n_seeds-1,0.975), ~2.03-2.26 for the "
            "seed counts used here). As of this pass, every CSV in results_learning_v2/ emits BOTH: "
            "Y_*_error = SEM (std/sqrt(n_seeds), matching the paper's stated semantics going "
            "forward) and Y_*_ci95 = the previous 95% CI half-width (kept so anything that depended "
            "on the old Y_*_error numbers can still find them, just renamed). This is a genuine "
            "semantic change to what Y_*_error already meant in results_learning/ (the pre-audit "
            "tree), not merely an added column -- see FINDINGS.md and build_diff_report.py's output "
            "for exactly which numbers moved for this reason alone vs. for physics reasons (Change 1)."
        ),
        "seeds": {
            "default_n_seeds": N_SEEDS_DEFAULT,
            "per_experiment": {
                "E1_convergence": 30,
                "E2_cost_of_learning": N_SEEDS_DEFAULT,
                "E3_pit_bias_microbenchmark": "not seed-averaged (single very-long deterministic run, T=5e7 slots, to isolate estimator bias from seed noise)",
                "E3_pit_bias_impact": N_SEEDS_DEFAULT,
                "E4_exploration": N_SEEDS_DEFAULT,
                "E5_full_comparison": N_SEEDS_DEFAULT,
                "E_ID_identifiability": "analytical (compute_M), not seed-averaged -- a deterministic function of (config, world, lambda)",
                "P1_dual_convergence": "trace: 1 seed per budget (deterministic ascent trajectory); lambda_vs_budget: 10",
                "P2_skew0_matched": N_SEEDS_DEFAULT,
                "P3_turnover": N_SEEDS_DEFAULT,
                "P4_producers_fixedratio": N_SEEDS_DEFAULT,
            },
            "note": (
                "Seeds vary only the arrival sequence (rng_arrivals) and link/duty-cycle outcome "
                "draws (rng_net); producer parameters (D_TRUE, N_LINK) are drawn once per world "
                "and held fixed across seeds within an experiment -- this matches the existing "
                "notebooks' own convention (module-level D_TRUE/N_LINK draws, reused by "
                "reset_state(seed) which only reseeds rng/rng_net), not a new choice made here. "
                "Where the previous default appeared to be a single fixed seed (many one-off "
                "notebook comparison cells hardcode seed=0 with no averaging), every new "
                "experiment in this deliverable averages over N_SEEDS independent seeds instead."
            ),
        },
        "horizon": {
            "T_SLOTS": fwd.T_SLOTS,
            "warmup_slots_discarded": 0,
            "warmup_note": (
                "No warm-up interval is discarded before collecting steady-state statistics in "
                "any experiment here (matching the existing notebooks' own run_simulation, which "
                "also reports SAT=served/issued over the full horizon with no warm-up split). "
                "Spot-checked at the forwarding baseline (oracle, LAM calibrated to target energy "
                "2.0, 5 seeds): excluding the first 2000 slots changes SAT by at most 0.0008 "
                "(full-horizon 0.5590-0.5601 vs. warm-up-excluded 0.5582-0.5604) -- at "
                "T_SLOTS=20000 the transient documented in E2's checkpoint trajectories "
                "(stabilizing by ~1000-2000 slots) is too small a fraction of the horizon to "
                "matter for cumulative full-horizon metrics. E2 is exempt by design: its "
                "transient is the reported result, not something to warm up past. This spot-check "
                "predates Change 1 (the period-held-state fix); not re-verified after it, but the "
                "relevant timescale (T_D=40 slots to reach one duty-cycle period) is unchanged by "
                "that fix, so the conclusion (2000 slots >> transient) is expected to still hold."
            ),
        },
        "forwarding_suite": {
            **{f.name: getattr(fwd, f.name) for f in dataclasses.fields(fwd)},
            "PROBE_BUDGET": fwd.PROBE_BUDGET,
            "d_i_range": [fwd.D_LOW, fwd.D_HIGH],
            "n_i_range": [fwd.N_LINK_LOW, fwd.N_LINK_HIGH],
            "d_i_n_i_distribution": "i.i.d. Uniform on the given range per producer (PreFACE_forwarding.ipynb cell 3)",
            "source": "PreFACE_forwarding.ipynb cells 2-3 (N, C, GAMMA, S, T_D, C_ENERGY, B, C_H, T_SLOTS, D_TRUE, N_LINK)",
        },
        "caching_suite": {
            **{f.name: getattr(cache, f.name) for f in dataclasses.fields(cache)},
            "PROBE_BUDGET": cache.PROBE_BUDGET,
            "d_i_range": [cache.D_LOW, cache.D_HIGH],
            "n_i_range": [cache.N_LINK_LOW, cache.N_LINK_HIGH],
            "d_i_n_i_distribution": (
                "d_i fixed at 0.5 for every producer (D_LOW=D_HIGH); n_i is NOT i.i.d. -- two "
                "linspace ramps from N_LINK_HIGH down to the midpoint and from N_LINK_LOW up to "
                "the midpoint, concatenated (PreFACE_caching2.ipynb cell 2's build_n_link), "
                "i.e. a bimodal, rank-correlated link-quality profile, not a random draw."
            ),
            "source": "PreFACE_caching2.ipynb cells 1-2",
            "usage_note": (
                "Listed here per the Part 2 spec ('Two configurations') but not exercised by any "
                "CSV in this deliverable: every E1-E5/P1-P4 output is a forwarding-suite artifact "
                "(file names and the task's own experiment list are forwarding-only); the learned "
                "estimators/engine are suite-agnostic and would apply unchanged if a caching-suite "
                "learning experiment were added later."
            ),
        },
        "learning_defaults": {
            "N_D_ESTIMATOR": fwd.N_D_ESTIMATOR,
            "N_D_ESTIMATOR_note": (
                "Change 2 (audit finding): default changed from the pre-audit 'config_phase' "
                "(a held-awake CONFIG_PROBES=500 phase per producer, 25,000 probes for N=50, never "
                "charged against energy_spent -- a real subsidy) to 'postsuccess': n_hat is "
                "estimated online from probes made after a period's first success (clean "
                "Bernoulli(n_i) trials once Change 1's period-held state makes Assumption 3 valid), "
                "d_hat via the existing DHatEstimator machinery fed by that live n_hat. 'mle' and "
                "'moments' (joint estimation from (M,k) period records) are also implemented and "
                "unit-tested (tests/test_joint_estimators.py) but not used as any experiment's "
                "default series. 'config_phase' is kept for comparison; when selected, its probes "
                "ARE now charged against energy_spent (previously not)."
            ),
            "CONFIG_PROBES": fwd.CONFIG_PROBES,
            "CONFIG_PROBES_note": "default changed 500 -> 0: N_D_ESTIMATOR='postsuccess' needs no held-awake phase at all. Set >0 only with N_D_ESTIMATOR='config_phase'.",
            "Q_HAT_FLOOR": fwd.Q_HAT_FLOOR,
            "D_HAT_PRIOR": fwd.D_HAT_PRIOR,
            "D_MIN": fwd.D_MIN,
            "D_MIN_note": "spec-mandated default (0.05); NOT tuned even though it is empirically a weak remedy at this suite's energy scale -- see FINDINGS.md E4.",
            "EPS_A": fwd.EPS_A,
            "EPS_B": fwd.EPS_B,
            "EPS_note": "not spec-mandated (unlike D_MIN); tuned so expected total exploration probes over a 20k-slot horizon is a multiple of N -- see preface/config.py.",
            "explore_default_for_E2_E3_E5_headline_series": "epsilon",
            "explore_identify_note": (
                "Change 3 adds a fourth EXPLORE mode, 'identify': deterministically forces a "
                "second probe on any pending producer stuck at exactly one pre-confirmation probe "
                "this period with no success yet, until it reaches M>=2 at least once -- a targeted "
                "identifiability remedy, distinct from epsilon's random coverage. Compared against "
                "none/floor/epsilon in E4; not used as any other experiment's default."
            ),
        },
        "change_1_root_defect_fix": (
            "Duty-cycle hidden state is now held per real T_D-aligned calendar period "
            "(world.PERIOD_ON, world.OFFSET), looked up fresh at every probe rather than drawn once "
            "per episode and cached (the pre-audit bug: forward_step_core redrew hidden_on per "
            "episode, so two episodes for the same producer inside one T_D window got independent "
            "draws, while forward_step_la already read the real calendar -- oracle/FRESH/learned "
            "were running against different physics than LA). Belief and the per-period probe "
            "count/confirmation status now persist across episode boundaries within one period "
            "(reset only at a period transition); once a period's first success occurs, belief is "
            "set to 1.0 (Assumption 3: the producer is provably awake for the rest of the period) "
            "and further probes are clean Bernoulli(n_i) trials. This is a physics change: it moves "
            "SAT/HR/RToF for every policy, most visibly FRESH. See FINDINGS.md."
        ),
    }

    out_path = OUTPUT_ROOT / "sim_config.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(config, f, indent=2, default=str)
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
