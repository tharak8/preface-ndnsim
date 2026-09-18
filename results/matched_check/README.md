# matched_check

Reduced-scale ndnSIM-vs-Python validation data — see [`docs/CORRECTNESS.md`](../../docs/CORRECTNESS.md)
for the write-up. Regenerate from scratch:

```
python3 run_all_sweeps.py           # drives ns3.35-ndn-preface-simulation-debug, ~76-90 runs
python3 run_python_side_full.py     # preface/engine.py at the same T_SLOTS/seeds/lambda
python3 make_plots.py               # renders fig_cache/energy/producers/mcrank.png
```

- `all_sweeps.csv` / `all_sweeps.json` — ndnSIM sweep results (`figure,X,arm,seed,...,crashed`)
- `python_side_full.json` — matched Python reference points
- `fig_*.png` — the 4 comparison plots
- `raw2/<tag>/` (gitignored) — per-run ndnSIM traces (`rate-trace.txt`, `app-delays.txt`,
  `run.log`, and for the mcrank runs, `probe-counts.txt`)
