"""Cross-seed aggregation.

Change 4 (audit finding): the paper's Section IX-B describes reported error
bars as "standard errors" and quotes gaps as multiples of
e_c = sqrt(e_PA^2 + e_base^2) -- a standard-error combination rule, not a
CI-half-width one. The pre-audit code reported 95% Student's-t CI half-widths
in every `Y_*_error` column instead (confirmed byte-for-byte against
results/forwarding/2026_1forwarding_SAT_energy.csv and
results/caching/2026_caching_SAT.csv during the original read) -- a
comparable but numerically different quantity, off by the t-critical-value
factor (~2.03-2.26 for the seed counts used here). Both are now emitted
everywhere: `Y_*_error` = SEM (matches the paper's stated semantics going
forward), `Y_*_ci95` = the previous CI half-width (kept so nothing that
depended on the old numbers has to guess what changed). This is a semantic
change to what `_error` already meant, not just an added column -- called out
explicitly in every diff report and in sim_config.json's error_convention key,
per the task's instruction not to change it silently.
"""
from __future__ import annotations

import numpy as np
from scipy import stats as scipy_stats


def sem(std: float, n_seeds: int) -> float:
    """Standard error of the mean -- what the paper's Section IX-B calls
    "standard errors" and combines via e_c = sqrt(e_PA^2 + e_base^2)."""
    if n_seeds <= 1:
        return 0.0
    return std / np.sqrt(n_seeds)


def ci_halfwidth(std: float, n_seeds: int, conf: float = 0.95) -> float:
    """95% Student's-t CI half-width -- the pre-audit meaning of `Y_*_error`,
    now emitted separately as `Y_*_ci95` (see module docstring)."""
    if n_seeds <= 1:
        return 0.0
    t_crit = scipy_stats.t.ppf(0.5 + conf / 2, df=n_seeds - 1)
    return t_crit * std / np.sqrt(n_seeds)


def error_pair(std: float, n_seeds: int) -> tuple[float, float]:
    """(SEM, CI95 half-width) -- the two values every Y_*_error/Y_*_ci95
    column pair in this deliverable's CSVs is built from."""
    return sem(std, n_seeds), ci_halfwidth(std, n_seeds)


def aggregate_runs(runs: list[dict], keys: list[str] | None = None) -> dict:
    """mean / std / SEM / 95% CI half-width over a list of per-seed scalar result dicts."""
    if keys is None:
        keys = [k for k, v in runs[0].items() if np.isscalar(v)]
    out = {"n_seeds": len(runs)}
    for k in keys:
        vals = np.array([r[k] for r in runs], dtype=float)
        std = float(np.nanstd(vals))
        out[k] = float(np.nanmean(vals))
        out[k + "_std"] = std
        out[k + "_error"] = sem(std, len(runs))
        out[k + "_ci95"] = ci_halfwidth(std, len(runs))
    return out


def rmse(estimate: np.ndarray, truth: np.ndarray) -> float:
    return float(np.sqrt(np.mean((np.asarray(estimate) - np.asarray(truth)) ** 2)))
