"""Greedy index rule (23) vs the exact optimum of the joint MDP (21a), Case 1.

Small instances only: N producers, K consumers, period T_D, infinite CS.
State after the slot's arrivals: per item either 'C' (cached, producer answered)
or (m, i): m unanswered probes this period, i requests waiting in the PIT.
A request served at slot t earns T_R^t = T_D - t; a probe costs lam (e_p = 1).
Both policies are evaluated exactly on the same model; the optimum may also probe
items with no request waiting (prefetch), which the greedy rule never does.
"""
import itertools, functools, math, sys
import numpy as np

def arrivals(K, gamma, q):
    """Multinomial over K consumers: list of (counts tuple, prob)."""
    N = len(q)
    p = [1 - gamma] + [gamma * x for x in q]
    out = {}
    for combo in itertools.product(range(N + 1), repeat=K):
        pr = math.prod(p[c] for c in combo)
        cnt = tuple(sum(1 for c in combo if c == n + 1) for n in range(N))
        out[cnt] = out.get(cnt, 0.0) + pr
    return list(out.items())

def solve(w, l, q, K, gamma, TD, lam, only=None):
    N = len(w)
    A = arrivals(K, gamma, q)
    d = [K * gamma * x for x in q]
    def belief(n, m):
        a = w[n] * (1 - l[n]) ** m
        return a / (a + 1 - w[n])

    def next_slot(t, items, V):
        """Expected value of drawing slot t+1's arrivals into `items`, then V(t+1, .)."""
        if t + 1 >= TD:
            return 0.0, 0.0, 0.0
        tr = TD - (t + 1)
        u = e = g = 0.0
        for cnt, pr in A:
            hit = 0.0
            new = []
            for n, st in enumerate(items):
                if st == 'C':
                    hit += cnt[n] * tr; new.append('C')
                else:
                    new.append((st[0], st[1] + cnt[n]))
            vu, ve, vg = V(t + 1, tuple(new))
            u += pr * (hit + vu); e += pr * ve; g += pr * (hit + vg)
        return (u, e, g)

    def step(t, items, a, V):
        """Return (U, E, lagr) of taking action a at (t, items), then following V."""
        tr = TD - t
        if a is None:
            return next_slot(t, items, V)
        m, i = items[a]
        b = belief(a, m)
        ps = b * l[a]
        succ = list(items); succ[a] = 'C'
        fail = list(items); fail[a] = (m + 1, i)
        s = next_slot(t, tuple(succ), V)
        f = next_slot(t, tuple(fail), V)
        U = ps * (i * tr + s[0]) + (1 - ps) * f[0]
        E = 1 + ps * s[1] + (1 - ps) * f[1]
        return (U, E, U - lam * E)

    @functools.lru_cache(maxsize=None)
    def Vopt(t, items):
        best = step(t, items, None, Vopt)
        for n, st in enumerate(items):
            if st != 'C':
                r = step(t, items, n, Vopt)
                if r[2] > best[2] + 1e-12:
                    best = r
        return best

    @functools.lru_cache(maxsize=None)
    def Vopt_nopf(t, items):
        """Optimum without prefetch: probe only items with a request waiting."""
        best = step(t, items, None, Vopt_nopf)
        for n, st in enumerate(items):
            if st != 'C' and st[1] >= 1:
                r = step(t, items, n, Vopt_nopf)
                if r[2] > best[2] + 1e-12:
                    best = r
        return best

    def make_greedy(weight):
        @functools.lru_cache(maxsize=None)
        def V(t, items):
            tr = TD - t
            cand = [(weight(n, st) * belief(n, st[0]) * l[n] * tr - lam, -n, n)
                    for n, st in enumerate(items) if st != 'C' and st[1] >= 1]
            a = None
            if cand:
                g, _, n = max(cand)
                if g >= 0:
                    a = n
            return step(t, items, a, V)
        return V
    Vgreedy_i = make_greedy(lambda n, st: st[1])

    @functools.lru_cache(maxsize=None)
    def Vgreedy(t, items):
        tr = TD - t
        cand = [(d[n] * belief(n, st[0]) * l[n] * tr - lam, -n, n)
                for n, st in enumerate(items) if st != 'C' and st[1] >= 1]
        a = None
        if cand:
            g, _, n = max(cand)
            if g >= 0:
                a = n
        return step(t, items, a, Vgreedy)

    start = tuple((0, 0) for _ in range(N))
    # slot 0 arrivals into an empty CS
    def first(V):
        tot = [0.0, 0.0, 0.0]
        for cnt, pr in A:
            r = V(0, tuple((0, c) for c in cnt))
            tot = [a + pr * b for a, b in zip(tot, r)]
        return tot
    if only == 'opt':
        return first(Vopt)
    if only == 'greedy':
        return first(Vgreedy), first(Vgreedy_i)
    return first(Vopt), first(Vgreedy), sum(d) * TD, first(Vopt_nopf), first(Vgreedy_i)

def main():
    N = int(sys.argv[1]); TD = int(sys.argv[2]); n_inst = int(sys.argv[3])
    lams = [float(x) for x in sys.argv[4].split(',')]
    K, gamma, z = 2, 0.5, 0.8
    rng = np.random.default_rng(7 + N)
    q = np.arange(1, N + 1) ** -z; q = list(q / q.sum())
    import csv
    out = f'analysis_random_arrivals/greedy_vs_dp_N{N}.csv'
    with open(out, 'w', newline='') as f:
        wr = csv.writer(f)
        wr.writerow(['N', 'K', 'gamma', 'TD', 'lam', 'inst', 'L_opt', 'L_opt_nopf', 'L_greedy_i', 'L_greedy',
                     'U_opt', 'U_greedy', 'E_opt', 'E_greedy', 'req'])
        for inst in range(n_inst):
            w = list(rng.uniform(0.3, 0.9, N)); l = list(rng.uniform(0.5, 0.95, N))
            for lam in lams:
                o, g, req, onp, gi = solve(w, l, q, K, gamma, TD, lam)
                wr.writerow([N, K, gamma, TD, lam, inst, o[2], onp[2], gi[2], g[2], o[0], g[0], o[1], g[1], req])
                f.flush()
                print(inst, lam, f"opt={o[2]:.3f} nopf={onp[2]:.3f} greedy_i={gi[2]:.3f} greedy={g[2]:.3f}", flush=True)

if __name__ == '__main__':
    main()
