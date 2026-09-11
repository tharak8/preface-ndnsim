"""Shared helpers for the experiment scripts: CSV writer (matching the existing
notebooks' column-naming convention exactly, checked byte-for-byte against
results/forwarding/*.csv and results/caching/*.csv), N_SEEDS management, and a
wall-clock/peak-memory timer for the Part 4 performance measurement.
"""
from __future__ import annotations

import csv
import os
import resource
import time
from pathlib import Path

import numpy as np

from preface.config import forwarding_suite
from preface.metrics import error_pair
from preface.world import World

# Change 1 (root-defect audit) moved SAT/HR/RToF numbers across every
# experiment -- these outputs are written to a NEW directory, never
# overwriting the pre-audit results_learning/ tree from the first pass.
OUTPUT_ROOT = Path(os.environ.get("PREFACE_OUTPUT_ROOT", "results_learning_v2"))
PRE_AUDIT_ROOT = Path("results_learning")  # the pre-Change-1 tree, used only as the diff report's baseline
LOG_PATH = OUTPUT_ROOT / "run_log.jsonl"

# Every N_SEEDS choice used anywhere in the new experiments, recorded once here
# so sim_config.json and RESULTS.md can cite a single source of truth.
N_SEEDS_DEFAULT = 10


def series_dual(runs: list[dict], key: str, n_seeds: int | None = None) -> tuple[float, float, float]:
    """(mean, SEM, CI95) for `key` across a list of per-seed result dicts.
    Change 4: every reported series goes through this exact pair so
    Y_*_error (SEM) and Y_*_ci95 are always mutually consistent."""
    vals = np.array([r[key] for r in runs], dtype=float)
    n = n_seeds if n_seeds is not None else len(runs)
    se, ci95 = error_pair(float(vals.std()), n)
    return float(vals.mean()), se, ci95


MASTER_N = 100  # matches the sweep's max producer count
_master_rng = np.random.default_rng(1000)
_duty_rng = np.random.default_rng(1002)


def _build_master(cfg):
    D_TRUE_MASTER = _master_rng.uniform(cfg.D_LOW, cfg.D_HIGH, MASTER_N)
    N_LINK_MASTER = _master_rng.uniform(cfg.N_LINK_LOW, cfg.N_LINK_HIGH, MASTER_N)
    OFFSET_MASTER = _duty_rng.integers(0, cfg.T_D, size=MASTER_N)
    n_periods = (cfg.T_SLOTS + cfg.T_D) // cfg.T_D + 2
    PERIOD_ON_MASTER = _duty_rng.random((MASTER_N, n_periods)) < D_TRUE_MASTER[:, None]
    return D_TRUE_MASTER, N_LINK_MASTER, OFFSET_MASTER, PERIOD_ON_MASTER


_D_TRUE_MASTER, _N_LINK_MASTER, _OFFSET_MASTER, _PERIOD_ON_MASTER = _build_master(forwarding_suite())


def sliced_world(cfg) -> World:
    """Slice the first cfg.N producers from a shared master pool (mirrors
    MACLaRN_forwarding.ipynb cell 44's set_scenario), so a producer-count
    sweep only adds producers rather than resampling everyone. Used by any
    experiment that sweeps N (E5's producers axis, P4)."""
    D_TRUE = _D_TRUE_MASTER[: cfg.N]
    N_LINK = _N_LINK_MASTER[: cfg.N]
    OFFSET = _OFFSET_MASTER[: cfg.N]
    n_periods = (cfg.T_SLOTS + cfg.T_D) // cfg.T_D + 2
    PERIOD_ON = _PERIOD_ON_MASTER[: cfg.N, :n_periods]
    ranks = np.arange(1, cfg.N + 1)
    p_pop = ranks ** (-cfg.S)
    p_pop = p_pop / p_pop.sum()
    RHO = cfg.C * cfg.GAMMA * p_pop
    return World(D_TRUE=D_TRUE, N_LINK=N_LINK, p_pop=p_pop, RHO=RHO, OFFSET=OFFSET, PERIOD_ON=PERIOD_ON)


def write_csv(path, headers: list[str], rows: list[list]) -> Path:
    path = OUTPUT_ROOT / path if not str(path).startswith(str(OUTPUT_ROOT)) else Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)
    print(f"wrote {path} ({len(rows)} rows, {len(headers)} cols)")
    return path


class Timer:
    """Wall-clock + peak RSS delta, used to measure per-slot cost (Part 4:
    'Report wall-clock and peak memory per slot')."""

    def __enter__(self):
        self.rss_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.wall_seconds = time.perf_counter() - self.t0
        # ru_maxrss is a running peak for the whole process (not resettable on
        # macOS/BSD), so peak_rss_bytes is the peak *up to and including* this
        # block, not exclusively attributable to it; still informative as an
        # upper bound and is documented as such wherever it's reported.
        rss_after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # macOS reports ru_maxrss in bytes; Linux reports it in kilobytes.
        unit = 1 if os.uname().sysname == "Darwin" else 1024
        self.peak_rss_bytes = rss_after * unit
