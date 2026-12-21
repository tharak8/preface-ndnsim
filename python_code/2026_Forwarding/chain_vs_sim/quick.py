import time
from chain import Setup, evaluate
from sim import simulate
S = Setup(N=4, K=2, gamma=0.6, z=0.8, w=[0.5, 0.7, 0.6, 0.8], ell=[0.9, 0.6, 0.8, 0.7], cap=2, T_D=8, lam=0.0)
t0 = time.time(); ex = evaluate(S); t1 = time.time()
mc = simulate(S, 200000, 1); t2 = time.time()
print({k: round(v, 4) for k, v in ex.items()}, f"{t1-t0:.1f}s")
print({k: round(v, 4) for k, v in mc.items()}, f"{t2-t1:.1f}s")
