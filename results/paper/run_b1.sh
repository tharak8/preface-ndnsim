#!/bin/sh
# The whole campaign under the one-transmission-per-minislot model (B = 1, radio gate on),
# 2026-10-23. Lambdas for the calibrated figures are already in lambda.json (calibrate.py
# nominal energy cache cache_lru mcrank); every other runner calibrates its own.
#
# Order: the short paper's figures first, then the tables and robustness campaigns.
cd "$(dirname "$0")"
export PREFACE_BIN="$PWD/bin/sim-v6/ns3.35-ndn-preface-simulation-optimized"
W=52
set -x
python3 run_grid.py energy producers skew gamma cache cache_lru mcrank mcrank_worlds --workers $W || exit 1
python3 run_curves.py --workers $W                                   || exit 1
# delay_percentiles/ is the frontier campaign itself: run_curves records p50/p95/p99 per run.
mkdir -p delay_percentiles && cp curves_runs.csv delay_percentiles/curves_runs.csv
python3 run_stopping.py --workers $W                                 || exit 1
python3 run_caching.py --workers $W                                  || exit 1
python3 run_worlds.py --workers $W                                   || exit 1
python3 run_nominal_satd.py --workers $W                  || exit 1
python3 run_learned.py --workers $W                       || exit 1
python3 run_burst.py --workers $W                                    || exit 1
python3 run_wake.py --workers $W                                     || exit 1
python3 run_contention.py --workers $W                               || exit 1
echo "=== B1 CAMPAIGN COMPLETE ==="
