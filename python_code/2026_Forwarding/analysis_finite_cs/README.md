# Finite Content Store (K < N) at R_D = T_D: model vs simulation vs ndnSIM

One probe per minislot (B = 1) and one common duty-cycle period everywhere: the model, the
simulation and ndnSIM (`probeBudget = radioCap = 1`, `--stagger=false`, p2p links with loss
1 - beta). Each minislot the router probes the one waiting item of largest index.

- `model_phased.py`: the model. Items stepped together on one clock; an item gets the minislot
  with the probability that no other item waits with a larger index (items independent given
  the slot); a copy is blocked once K items of larger utility hold a copy of their period
  (Poisson-binomial over first-fetch probabilities). Optional per-producer phases and in-slot
  instants. With a common period and the minislot clock it equals `fixed_rank_b1.py`.
- `fixed_rank.py`: the relaxed-radio version, exact; checked against Explanation/toy-example/toy3.py.
- `sim.py`: `simulate_phased` simulates the same system (consumers, one radio, phases, in-slot
  instants); `simulate` is the aligned, minislot-clock version.
- `evaluate.py`: the paper's short-retention capacity sweep (`retention_matched`, K=1..10,
  links [0.5,0.95], LU and CALU, calibrated lambda): model, Prop. 6, simulation, ndnSIM.
  `evaluate.log`, `results.csv`. `evaluate_wide.py`: links [0.01,0.8], simulation only.
- `ndnsim_aligned.py`: the ndnSIM runs with `--stagger=false`, 20 seeds (`ndnsim_aligned.csv`).
- `phases_world1.npy`: ndnSIM's producer phases for world seed 1 (staggered runs).

## Matching ndnSIM (2026-11-13)

The model first missed ndnSIM's RToF by 9%. Three differences between ndnSIM and the model:

1. `--stagger=true` (default) gives each producer its own period phase; the paper has one common
   period. With B = 1, staggering raises RToF by ~19%. Decision: common period.
2. ndnSIM measures freshness in continuous time: requests arrive at 0.2027 of a minislot, the
   probe pass is at 0.40, a successful fetch is delivered at 0.8885 (a failed probe resolves at
   the next 0.40). The model takes freshness, the probe index and the store utility at those
   instants (`th_hit`, `th_probe`, `th_fetch`); on the minislot clock ('paper' column) RToF is
   ~8% higher.
3. `issued` counts 236 NFD management Interests per run (measured with gamma = 0). Subtracted
   here; it lowers every ndnSIM SAT/HR/RToF by 1.2% at 20000 slots.

## Results, mean absolute relative error (%), K = 1..10, LU and CALU

| against | model | Prop. 6 |
|---|---|---|
| simulation | SAT 0.20, HR 2.17, RToF 0.39 | SAT 3.12, HR 6.10 |
| ndnSIM (20 seeds, common period) | SAT 0.29, HR 3.25, RToF 0.47 | SAT 3.00, HR 7.22 |

Simulation vs ndnSIM: SAT 0.13, HR 1.06, RToF 0.10. LU and CALU differ by < 1e-3 at R_D = T_D.
With staggered phases the one-probe grant (independence across items) is 4-5% high; on the
two-sensor toy it is ~3% low against the exact joint chain.
