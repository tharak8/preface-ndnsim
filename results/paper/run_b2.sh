#!/bin/sh
# The publication-clock campaign (sim-v7, 2026-10-28), stage 1: every per-point lambda. The
# fixed-lambda sweeps are energy-matched from this campaign on (spec.py), so they calibrate too.
# Stage 2 (run_b2_runs.sh) needs harness.LAM_FIXED set from this stage's nominal entries first.
cd "$(dirname "$0")"
export PREFACE_BIN="$PWD/bin/sim-v7/ns3.35-ndn-preface-simulation-optimized"
set -x
python3 calibrate.py nominal energy cache cache_lru mcrank producers producers_fixedratio skew gamma --workers 54 || exit 1
echo "=== B2 CALIBRATION COMPLETE ==="
