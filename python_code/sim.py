"""
Discrete-time simulator for the energy-constrained cross-layer retrieval model
(duty-cycled producers, lossy links, Zipf/Bernoulli demand, PIT aggregation,
popularity-freshness caching, demand-weighted probing threshold).
"""
import numpy as np

rng = np.random.default_rng(0)

# ---------------- Parameters ----------------
N = 50                 # catalogue size = number of producers (Assumption 1: 1-1 correspondence)
C = 200                # consumers
GAMMA = 0.05           # per-consumer per-slot request probability
S = 0.8                # Zipf skew exponent
T_D = 20               # content lifetime, in slots
C_ENERGY = 1.0         # energy cost per probe
B = 5.0                # energy budget per slot
LAM = 2.0              # Lagrange shadow price (fixed here; no dual update)
C_H = 10               # cache capacity
T_SLOTS = 20_000       # simulation horizon

D_TRUE = rng.uniform(0.3, 0.9, N)     # true duty-cycle "on" probability, producer i
N_LINK = rng.uniform(0.5, 0.95, N)    # per-probe link success probability, producer i

ranks = np.arange(1, N + 1)
p_pop = ranks ** (-S)
p_pop = p_pop / p_pop.sum()
RHO = C * GAMMA * p_pop               # mean per-slot arrival rate, content c

PROBE_BUDGET = max(1, int(B / C_ENERGY))   # probes/slot the single radio can afford

# ---------------- State ----------------
cache_born = {}       # content -> slot its cached copy was produced (ages from here)
episode_start = {}    # content -> slot the current fetch attempt began
hidden_on = {}         # content -> true duty-cycle state for this episode (fixed per Assumption 2)
belief = {}            # content -> current belief d^(m)
waiting = {}           # content -> consumers aggregated on the in-flight fetch (PIT)

issued = served = hits = 0
energy_spent = 0.0
J = 0.0


def residual(born, now):
    return T_D - (now - born)


for t in range(T_SLOTS):
    # (v, tail of previous slot) expire stale cached copies
    for c in [c for c, born in cache_born.items() if residual(born, t) <= 0]:
        del cache_born[c]

    # (i)-(iii) admit arrivals: serve cache hits, aggregate onto in-flight fetches, or start new ones
    arrivals = rng.binomial(C, GAMMA * p_pop)
    for c in np.flatnonzero(arrivals):
        n_arr = int(arrivals[c])
        issued += n_arr

        if c in cache_born:
            hits += n_arr
            served += n_arr
            J += n_arr * residual(cache_born[c], t)
        elif c in episode_start:
            waiting[c] = waiting.get(c, 0) + n_arr
        else:
            episode_start[c] = t
            hidden_on[c] = rng.random() < D_TRUE[c]
            belief[c] = D_TRUE[c]
            waiting[c] = n_arr

    # (iv) advance retrieval: single radio serialises probing, budget probes/slot,
    # spent on the highest marginal-gain pending fetches that still clear the
    # threshold rule (Eq. 8); others are abandoned.
    ranked = []
    for c in episode_start:
        remaining = T_D - (t - episode_start[c])
        gain = RHO[c] * belief[c] * N_LINK[c] * remaining - LAM * C_ENERGY if remaining > 0 else -np.inf
        ranked.append((gain, c, remaining))
    ranked.sort(key=lambda x: x[0], reverse=True)

    probed = 0
    for gain, c, remaining in ranked:
        if gain < 0 or remaining <= 0:
            del episode_start[c], hidden_on[c], belief[c], waiting[c]   # abandon: unserved
            continue
        if probed >= PROBE_BUDGET:
            continue
        probed += 1
        energy_spent += C_ENERGY

        success = hidden_on[c] and (rng.random() < N_LINK[c])
        if success:
            served += waiting[c]
            J += waiting[c] * remaining

            utility_new = RHO[c] * remaining
            if len(cache_born) < C_H:
                cache_born[c] = episode_start[c]
            else:
                worst_c = min(cache_born, key=lambda k: RHO[k] * residual(cache_born[k], t))
                if utility_new > RHO[worst_c] * residual(cache_born[worst_c], t):
                    del cache_born[worst_c]
                    cache_born[c] = episode_start[c]

            del episode_start[c], hidden_on[c], belief[c], waiting[c]
        else:
            d, ni = belief[c], N_LINK[c]
            belief[c] = d * (1 - ni) / (d * (1 - ni) + (1 - d))

# ---------------- Report ----------------
print(f"issued          = {issued}")
print(f"served          = {served}")
print(f"SAT             = {served / issued:.4f}")
print(f"HR (per-request)= {hits / issued:.4f}")
print(f"J / issued      = {J / issued:.4f}")
print(f"mean energy/slot= {energy_spent / T_SLOTS:.4f}  (budget B={B})")
