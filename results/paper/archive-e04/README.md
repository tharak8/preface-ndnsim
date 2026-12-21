Snapshot of the E*=0.4 (old nominal) campaign, taken 2026-11-23 before the E*=1 rerun.
- runs.csv, lambda.json, worlds_*.{csv,json}, nominal_satd.csv, learned/, wake/: raw runs at E*=0.4
- spec.py, harness.py, calibrate.py, run_*.py: the scripts as they were (NOMINAL_ENERGY=0.4)
- paper-results/, paper-data/: the generated macros and plotted CSVs of the manuscript at 0.4
- PreFACE.tex: the manuscript at that time (Fig. 8 already at E*=1)
To restore: copy the raw files back into results/paper/ and rerun the make_* generators.
