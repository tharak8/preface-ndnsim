"""The producer population ndnSIM actually runs, as a preface.world.World.

ndnSIM draws D_TRUE, N_LINK and the phase from the ns-3 RNG under --worldSeed; the Python
master pool behind experiments.common.sliced_world is a different population (only RHO, Zipf by
index, coincides). The header lines "H i d n rho phase" of a --probeLogFile run carry ndnSIM's
draw. Phase convention: ndnSIM's boundaries sit at phase + k*T_D, the engine's where
(t + OFFSET) % T_D == 0, so OFFSET = (T_D - phase) % T_D. PERIOD_ON is drawn afresh from D_TRUE.
"""
import numpy as np
from preface.world import World


def world_from_probe_log(path, cfg, seed=0):
    H = np.array([[float(x) for x in l.split()[1:]] for l in open(path) if l.startswith("H ")])
    d, n, rho, phase = H[:, 1], H[:, 2], H[:, 3], H[:, 4].astype(int)
    p_pop = rho / rho.sum()
    n_periods = (cfg.T_SLOTS + cfg.T_D) // cfg.T_D + 2
    on = np.random.default_rng(seed).random((len(d), n_periods)) < d[:, None]
    return World(D_TRUE=d, N_LINK=n, p_pop=p_pop, RHO=rho,
                 OFFSET=(cfg.T_D - phase) % cfg.T_D, PERIOD_ON=on)
