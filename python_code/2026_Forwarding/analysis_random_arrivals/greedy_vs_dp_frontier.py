"""Equal-energy comparison: the optimum of (21a) vs the greedy index rule (23), Case 1.

For each greedy point (price lam_g, energy E_g, freshness U_g), the constrained optimum at
energy E_g is found by bisecting the optimum's own price until two prices bracket E_g, and
mixing the two optimal policies (a randomized policy reaches any energy in between); its
freshness is the mix of theirs. gap = (U_opt - U_g) / U_opt.
Usage: N TD n_inst lam_list
"""
import sys, csv
import numpy as np
sys.path.insert(0, 'analysis_random_arrivals')
from greedy_vs_dp import solve

def opt_at_energy(w, l, q, K, gamma, TD, E_target, cache):
    def O(lam):
        if lam not in cache:
            u, e, _ = solve(w, l, q, K, gamma, TD, lam, only='opt')
            cache[lam] = (u, e)
        return cache[lam]
    lo, hi = 0.0, 1.0
    if O(lo)[1] <= E_target + 1e-9:
        return O(lo)[0]                      # budget not binding for the optimum
    while O(hi)[1] > E_target:
        hi *= 2
        if hi > 1e4:
            return O(hi)[0]
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        if O(mid)[1] > E_target:
            lo = mid
        else:
            hi = mid
    (u1, e1), (u2, e2) = O(lo), O(hi)        # e1 > E_target >= e2
    a = (E_target - e2) / (e1 - e2) if e1 > e2 else 0.0
    return a * u1 + (1 - a) * u2

def main():
    N, TD, n_inst = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    lams = [float(x) for x in sys.argv[4].split(',')]
    K, gamma, z = 2, 0.5, 0.8
    rng = np.random.default_rng(100 + N)
    q = np.arange(1, N + 1) ** -z; q = list(q / q.sum())
    out = open(f'analysis_random_arrivals/greedy_vs_dp_frontier_N{N}.csv', 'w', newline='')
    wr = csv.writer(out)
    wr.writerow(['N', 'K', 'gamma', 'TD', 'inst', 'policy', 'lam', 'E', 'U', 'U_opt_same_E', 'gap'])
    for inst in range(n_inst):
        w = list(rng.uniform(0.3, 0.9, N)); l = list(rng.uniform(0.5, 0.95, N))
        cache = {}
        for lam in lams:
            gd, gi = solve(w, l, q, K, gamma, TD, lam, only='greedy')
            for name, r in (('greedy_d', gd), ('greedy_i', gi)):
                U, E = r[0], r[1]
                if E < 1e-6:
                    continue                 # the rule never probes: no energy to compare at
                Uo = opt_at_energy(w, l, q, K, gamma, TD, E, cache)
                gap = (Uo - U) / Uo if Uo > 1e-9 else 0.0
                wr.writerow([N, K, gamma, TD, inst, name, lam, E, U, Uo, gap])
        out.flush()
        print('inst', inst, 'done', flush=True)

if __name__ == '__main__':
    main()
