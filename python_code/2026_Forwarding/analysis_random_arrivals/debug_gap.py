"""Why the random-arrival model does not match the simulator: add the model's assumptions to the
Python engine one at a time, at the nominal point, and see which one closes the gap.

  clock : an episode's clock starts at the producer's period start, not at its first request
          (episode_start drives the decision value, the freshness credited, the episode's
          expiry and the cached copy's expiry, so this one change aligns all four)
  radio : the one-probe radio relaxed (B large), as in Theorem 1
  cache : a fixed resident set, the top C_H items by demand, instead of LRU
With all three the engine implements the model, so it should reproduce
preface.analytical.analytical_prediction_random up to noise.
"""
import sys
import numpy as np
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding")
sys.path.insert(0, "/Users/tharak/ndnSIM/results/paper")
import preface.engine as E
from preface.config import forwarding_suite
from preface.analytical import analytical_prediction_random
from experiments.common import sliced_world
from harness import LAM_FIXED

_route, _admit = E.route_arrivals, E._admit_to_cache


def patched(clock, cache, H):
    def route(t, cfg, world, state, rng):
        out = _route(t, cfg, world, state, rng)
        if clock:
            for c in out[1]:
                state.episode_start[c] = t - (t + int(world.OFFSET[c])) % cfg.T_D
        return out

    def admit(cfg, world, state, c, t, rng_admit=None):
        if not cache:
            return _admit(cfg, world, state, c, t, rng_admit)
        if c in H:
            state.cache_born[c] = state.episode_start[c]
            state.last_used[c] = state.episode_start[c]
    E.route_arrivals, E._admit_to_cache = route, admit


def run(arm, clock, radio, cache, seeds):
    cfg = forwarding_suite(B=1000.0 if radio else 1.0, LAM=LAM_FIXED[arm])
    world = sliced_world(cfg)
    H = set(np.argsort(-world.RHO)[: cfg.C_H].tolist())
    patched(clock, cache, H)
    pol = E.ORACLE if arm == "proposed" else E.FRESH
    rs = [E.run_simulation(cfg, world, pol, s) for s in seeds]
    E.route_arrivals, E._admit_to_cache = _route, _admit
    g = lambda k: float(np.mean([r[k] for r in rs]))
    return g("SAT"), g("J_norm"), g("RToF"), g("HR"), g("mean_energy")


if __name__ == "__main__":
    seeds = range(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
    for arm in ("proposed", "fresh"):
        cfg = forwarding_suite(B=1.0); w = sliced_world(cfg)
        m = analytical_prediction_random(cfg, w, arm == "proposed", LAM_FIXED[arm])
        print(f"== {arm}: model SAT={m[0]:.4f} J={m[1]:.3f} HR={m[2]:.4f}", flush=True)
        for clock, radio, cache in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)):
            sat, J, rtof, hr, e = run(arm, clock, radio, cache, seeds)
            print(f"  clock={clock} radio={radio} cache={cache}: SAT={sat:.4f} J_norm={J:.3f}"
                  f" RToF={rtof:.3f} HR={hr:.4f} energy={e:.4f}", flush=True)
