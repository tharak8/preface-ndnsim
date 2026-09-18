"""Analytical Prop. 2 machinery: the deterministic worst-case retry count
compute_M implied by the threshold's stopping rule, and the "Pass 3"
contention-corrected SAT/HR/J_norm prediction (priority-rationed for
proposed, uniform-rationed for FRESH). Verbatim port of
PreFACE_forwarding.ipynb cell 49, promoted to a shared module (previously
duplicated across the E5/P3/P4 experiment scripts).

compute_M is a pure function of the belief-update recursion (Eqs. 9-11) and
does not depend on the physical duty-cycle timing model, so it is unaffected
by Change 1 (the period-held-state fix) -- only the *simulated* numbers this
is compared against move.
"""
from __future__ import annotations

import numpy as np

from .config import SimConfig
from .estimators import belief_update
from .world import World


def compute_M(cfg: SimConfig, world: World, use_rho: bool, lam: float) -> np.ndarray:
    """Analytical worst-case retry count per content: rounds until the
    threshold rule's gain first goes negative, assuming every probe fails."""
    M = np.zeros(cfg.N, dtype=int)
    for c in range(cfg.N):
        belief = world.D_TRUE[c]
        rho = world.RHO[c] if use_rho else 1.0
        m = 0
        while m < cfg.T_D:
            remaining = cfg.T_D - m
            # Same expected-energy price as forward_step_core (Remark 2), so
            # the analytical retry count tracks the rule as deployed once a
            # failure costs more than a success. E_FAIL_RATIO=1 is exact.
            p_succ = belief * world.N_LINK[c]
            e_bar = (cfg.C_ENERGY * (cfg.E_FAIL_RATIO + p_succ * (1.0 - cfg.E_FAIL_RATIO))
                     if cfg.PRICE_PREMIUM else cfg.C_ENERGY)
            gain = rho * belief * world.N_LINK[c] * remaining - lam * e_bar
            if gain < 0:
                break
            m += 1
            belief = belief_update(belief, world.N_LINK[c])
        M[c] = m
    return M


def _hc_from_Ps(cfg: SimConfig, world: World, Ps: np.ndarray, mc_batch: np.ndarray) -> np.ndarray:
    order = np.argsort(-world.RHO)
    H_idx = order[: cfg.C_H]
    hc = np.zeros(cfg.N)
    ps_h = Ps[H_idx]
    valid = ps_h > 0
    hc[H_idx[valid]] = (world.RHO[H_idx[valid]] * cfg.T_D) / (
        world.RHO[H_idx[valid]] * cfg.T_D + mc_batch[H_idx[valid]] / ps_h[valid])
    return hc


def analytical_prediction_corrected(cfg: SimConfig, world: World, use_rho: bool, lam: float):
    Mc0 = compute_M(cfg, world, use_rho, lam)
    Ps0 = world.D_TRUE * (1 - (1 - world.N_LINK) ** Mc0)
    mc = world.RHO / (1 - (1 - cfg.GAMMA * world.p_pop) ** cfg.C)
    hc0 = _hc_from_Ps(cfg, world, Ps0, mc)

    delta0 = world.D_TRUE * (1 - (1 - world.N_LINK) ** Mc0) / world.N_LINK + (1 - world.D_TRUE) * Mc0
    want = world.RHO * (1 - hc0) * delta0

    r = np.ones(cfg.N)
    total_want = want.sum()
    if use_rho:
        priority_key = world.RHO * world.D_TRUE * world.N_LINK
        order_priority = np.argsort(-priority_key)
        budget_left = cfg.PROBE_BUDGET
        for c in order_priority:
            if want[c] <= 0:
                continue
            serve = min(want[c], budget_left)
            r[c] = serve / want[c] if want[c] > 0 else 1.0
            budget_left = max(0.0, budget_left - serve)
    else:
        if total_want > cfg.PROBE_BUDGET:
            r[:] = cfg.PROBE_BUDGET / total_want

    Mc_eff = Mc0 * r
    Ps = world.D_TRUE * (1 - (1 - world.N_LINK) ** Mc_eff)
    hc = _hc_from_Ps(cfg, world, Ps, mc)

    SAT = np.sum(world.RHO * (hc + (1 - hc) * Ps)) / np.sum(world.RHO)
    J_norm = np.sum(world.RHO * (hc * cfg.T_D / 2 + (1 - hc) * Ps * cfg.T_D)) / np.sum(world.RHO)
    HR = np.sum(world.RHO * hc) / np.sum(world.RHO)
    return SAT, J_norm, HR


# ---------------------------------------------------------------------------
# Period-renewal model (re-derivation for Change 1's period-held physics).
#
# analytical_prediction_corrected above takes the *fetch episode* as the
# renewal cycle: each episode draws a fresh duty-cycle state, so an item with
# enough demand gets arbitrarily many independent chances and its hit rate
# tends to 1 as rho_c*T_D grows. Under Assumption 2 as the simulator now
# implements it, the renewal cycle is the T_D-aligned *duty-cycle period*:
# the hidden state is drawn once per period, the probe budget M_c is spent
# once per period, and a period in which the producer is asleep (or the M_c
# probes all fail) serves none of that period's requests, however many arrive.
# The per-request service probability is then bounded by P_s(c) <= d_i no
# matter how large the cache or the demand -- which is exactly the ceiling the
# episode-renewal model is missing, and the reason its error grew with K.
# ---------------------------------------------------------------------------

def analytical_prediction_period(cfg: SimConfig, world: World, use_rho: bool, lam: float):
    """SAT / J_norm / HR under the duty-cycle period as the renewal cycle.

    Per period of length T_D, for content c:
      P_s(c) = d_i (1 - (1-n_i)^{M_c})            success anywhere in the period
      requests per period  R_c = rho_c T_D, arriving in batches of mean m_c
      on success   -- the fetch serves the accumulated batch; later arrivals in
                      the period are hits if c is resident, and otherwise cost
                      a re-acquisition of 1/n_i probes (Assumption 3);
      on failure   -- nothing in that period is served.
    """
    Mc0 = compute_M(cfg, world, use_rho, lam)
    mc = world.RHO / (1 - (1 - cfg.GAMMA * world.p_pop) ** cfg.C)
    R_c = world.RHO * cfg.T_D                       # requests per period
    batches = np.maximum(R_c / np.maximum(mc, 1e-12), 1.0)  # aggregation groups per period

    order = np.argsort(-world.RHO)
    hot = np.zeros(cfg.N, dtype=bool)
    hot[order[: cfg.C_H]] = True

    def _energy_per_slot(Mc):
        Ps = world.D_TRUE * (1 - (1 - world.N_LINK) ** Mc)
        # identification phase, once per period (Lemma 1)
        ident = world.D_TRUE * (1 - (1 - world.N_LINK) ** Mc) / world.N_LINK + (1 - world.D_TRUE) * Mc
        # re-acquisition of non-resident items after the period's first success
        refetch = np.where(hot, 0.0, Ps * np.maximum(batches - 1.0, 0.0) / world.N_LINK)
        return (ident + refetch) / cfg.T_D, Ps

    want, _ = _energy_per_slot(Mc0)

    # Same contention rationing as the episode model: priority-ordered for the
    # demand-weighted rule (it probes its best candidate first), uniform for
    # FRESH (it has no ordering to express).
    r = np.ones(cfg.N)
    if use_rho:
        priority_key = world.RHO * world.D_TRUE * world.N_LINK
        budget_left = float(cfg.PROBE_BUDGET)
        for c in np.argsort(-priority_key):
            if want[c] <= 0:
                continue
            serve = min(want[c], budget_left)
            r[c] = serve / want[c]
            budget_left = max(0.0, budget_left - serve)
    else:
        total = want.sum()
        if total > cfg.PROBE_BUDGET:
            r[:] = cfg.PROBE_BUDGET / total

    Mc = Mc0 * r
    _, Ps = _energy_per_slot(Mc)

    # A period that succeeds serves every request in it; the first aggregation
    # group is served by the fetch itself, the rest are hits where resident.
    sat_c = Ps
    hit_share = np.where(hot, np.maximum(1.0 - 1.0 / batches, 0.0), 0.0)
    hc = Ps * hit_share

    w = world.RHO
    SAT = float(np.sum(w * sat_c) / np.sum(w))
    HR = float(np.sum(w * hc) / np.sum(w))
    J_norm = float(np.sum(w * (hc * cfg.T_D / 2 + (sat_c - hc) * cfg.T_D)) / np.sum(w))
    return SAT, J_norm, HR
