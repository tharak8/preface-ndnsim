"""Shared helpers for the revision experiments (R1-R6).

Two things the original experiment scripts did not need:

  * per-world producer draws. experiments/common.sliced_world slices ONE master
    pool built from a fixed RNG, so every seed in every experiment sees the same
    (d_i, n_i) population and the reported error bars are over arrival/channel
    randomness alone. `world_factory(world_id)` draws an independent producer
    population per world so error bars can be taken over worlds instead (R1).

  * a process pool. The revision re-runs are ~10x the original compute, and
    run_simulation is a pure function of (cfg, world, policy, seed), so it
    parallelises without any shared state.
"""
from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from preface.engine import run_simulation
from preface.metrics import error_pair
from preface.world import World

MASTER_N = 100
N_WORKERS = int(os.environ.get("PREFACE_WORKERS", "6"))


def world_factory(cfg, world_id: int) -> World:
    """An independent producer population, sliced to cfg.N. world_id indexes the
    population; seeds within a world vary only arrivals and channel outcomes."""
    rng = np.random.default_rng(10_000 + world_id)
    d_master = rng.uniform(cfg.D_LOW, cfg.D_HIGH, MASTER_N)
    n_master = rng.uniform(cfg.N_LINK_LOW, cfg.N_LINK_HIGH, MASTER_N)
    off_master = rng.integers(0, cfg.T_D, size=MASTER_N)
    n_periods = (cfg.T_SLOTS + cfg.T_D) // cfg.T_D + 2
    on_master = rng.random((MASTER_N, n_periods)) < d_master[:, None]

    ranks = np.arange(1, cfg.N + 1)
    p_pop = ranks ** (-cfg.S)
    p_pop = p_pop / p_pop.sum()
    return World(
        D_TRUE=d_master[: cfg.N], N_LINK=n_master[: cfg.N], p_pop=p_pop,
        RHO=cfg.C * cfg.GAMMA * p_pop, OFFSET=off_master[: cfg.N],
        PERIOD_ON=on_master[: cfg.N, :n_periods],
    )


def _run_one(task):
    cfg, world, policy, seed = task
    r = run_simulation(cfg, world, policy, seed=seed)
    return {k: r[k] for k in ("SAT", "HR", "J_norm", "mean_energy", "hits", "issued", "served")} | {
        "issued_by_c": r["issued_by_c"], "served_by_c": r["served_by_c"]}


def run_many(tasks, workers: int | None = None):
    """tasks: iterable of (cfg, world, policy, seed). Returns results in order."""
    workers = workers or N_WORKERS
    if workers <= 1:
        return [_run_one(t) for t in tasks]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(_run_one, tasks, chunksize=1))


def calibrate_parallel(cfg, world, policy, target_energy: float, seed: int = 0, iters: int = 12):
    """Bisection identical to preface.engine.calibrate_lambda (kept separate only
    so the revision scripts can call it from inside a worker process)."""
    lo, hi = 0.0, 50.0
    for _ in range(iters):
        mid = (lo + hi) / 2
        e = run_simulation(cfg.with_(LAM=mid), world, policy, seed=seed)["mean_energy"]
        if e > target_energy:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def agg(vals):
    a = np.asarray(vals, dtype=float)
    se, ci = error_pair(float(a.std()), len(a))
    return float(a.mean()), se, ci


def jain(sat_by_c):
    x = np.asarray(sat_by_c, dtype=float)
    x = x[~np.isnan(x)]
    return float((x.sum() ** 2) / (len(x) * (x ** 2).sum())) if len(x) else float("nan")


def head_tail_jain(cfg, world, r):
    issued, served = r["issued_by_c"], r["served_by_c"]
    order = np.argsort(-world.RHO)
    head = order[: max(1, cfg.N // 10)]
    tail = order[cfg.N // 2:]
    active = issued > 0
    sat_c = np.divide(served, issued, out=np.full_like(issued, np.nan, dtype=float), where=active)

    def wsat(idx):
        i, s = issued[idx], served[idx]
        return float(s.sum() / i.sum()) if i.sum() > 0 else float("nan")

    return wsat(head), wsat(tail), jain(sat_c[active])
