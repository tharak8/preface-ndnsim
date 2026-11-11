#!/bin/sh
# The publication-clock campaign (sim-v7, 2026-10-28), stage 2: every run, after run_b2.sh has
# filled lambda.json and harness.LAM_FIXED holds its nominal entries. Same order as run_b1.sh,
# plus producers_fixedratio and the shared-lambda control, which ran separately under sim-v6.
cd "$(dirname "$0")"
export PREFACE_BIN="$PWD/bin/sim-v7/ns3.35-ndn-preface-simulation-optimized"
export PREFACE_CONTENTION_BIN="$PWD/bin/sim-v7/ns3.35-ndn-preface-contention-optimized"
W=54
set -x
python3 run_grid.py energy producers producers_fixedratio skew gamma cache cache_lru mcrank mcrank_worlds --workers $W || exit 1
python3 run_curves.py --workers $W                                   || exit 1
mkdir -p delay_percentiles && cp curves_runs.csv delay_percentiles/curves_runs.csv
python3 run_stopping.py --workers $W                                 || exit 1
python3 run_caching.py --workers $W                                  || exit 1
python3 run_worlds.py --workers $W                                   || exit 1
python3 run_nominal_satd.py --workers $W                             || exit 1
python3 run_learned.py --workers $W                                  || exit 1
python3 run_shared_lambda.py --workers $W                            || exit 1
python3 run_burst.py --workers $W                                    || exit 1
python3 run_wake.py --workers $W                                     || exit 1
python3 run_contention.py --workers $W                               || exit 1
echo "=== B2 CAMPAIGN COMPLETE ==="
