"""Producer/demand world generation -- ports cells 3-4 of PreFACE_forwarding.ipynb
(D_TRUE/N_LINK draws) and cell 2 of PreFACE_caching2.ipynb (bimodal N_LINK ramp),
plus the real T_D-aligned duty-cycle background process used by the LA baseline."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .config import SimConfig


@dataclass
class World:
    D_TRUE: np.ndarray      # true duty-cycle "on" probability, producer i (Assumption 2)
    N_LINK: np.ndarray      # true per-probe link success probability, producer i (Assumption 3)
    p_pop: np.ndarray       # Zipf popularity distribution over content ranks (Eq. 4)
    RHO: np.ndarray         # true mean per-slot arrival rate per content (Eq. 3-4)
    OFFSET: np.ndarray      # real duty-cycle background (LA baseline only): per-producer phase offset
    PERIOD_ON: np.ndarray   # [producer, period] -> on/off, real T_D-aligned calendar process


def _bimodal_n_link(low: float, high: float, n: int) -> np.ndarray:
    """Two ramps meeting at the midpoint -- matches PreFACE_caching2.ipynb's build_n_link."""
    mid = 0.5 * (low + high)
    n_hi = n // 2
    first = np.linspace(high, mid, n_hi)
    second = np.linspace(low, mid, n - n_hi)
    return np.concatenate([second, first])


def make_world(cfg: SimConfig, rng: np.random.Generator) -> World:
    if cfg.D_LOW == cfg.D_HIGH:
        D_TRUE = np.full(cfg.N, cfg.D_LOW)
    else:
        D_TRUE = rng.uniform(cfg.D_LOW, cfg.D_HIGH, cfg.N)

    if cfg.N_LINK_BIMODAL:
        N_LINK = _bimodal_n_link(cfg.N_LINK_LOW, cfg.N_LINK_HIGH, cfg.N)
    else:
        N_LINK = rng.uniform(cfg.N_LINK_LOW, cfg.N_LINK_HIGH, cfg.N)

    ranks = np.arange(1, cfg.N + 1)
    p_pop = ranks ** (-cfg.S)
    p_pop = p_pop / p_pop.sum()
    RHO = cfg.C * cfg.GAMMA * p_pop

    n_periods = (cfg.T_SLOTS + cfg.T_D) // cfg.T_D + 2
    OFFSET = rng.integers(0, cfg.T_D, size=cfg.N)
    PERIOD_ON = rng.random((cfg.N, n_periods)) < D_TRUE[:, None]

    return World(D_TRUE=D_TRUE, N_LINK=N_LINK, p_pop=p_pop, RHO=RHO, OFFSET=OFFSET, PERIOD_ON=PERIOD_ON)
