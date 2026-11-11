#!/bin/bash
# Re-run the stock-NFD rows on sim-v8, whose generic (strategy-independent) accounting holds each
# request to the end of the period it arrived in under the publication clock. PrefaceStrategy
# rows are byte-identical between sim-v7 and sim-v8 and are kept.
set -ex
cd "$(dirname "$0")"
export PREFACE_BIN=$PWD/bin/sim-v8/ns3.35-ndn-preface-simulation-optimized
export PREFACE_CONTENTION_BIN=$PWD/bin/sim-v8/ns3.35-ndn-preface-contention-optimized
python3 run_curves.py --workers 54
mkdir -p delay_percentiles
cp curves_runs.csv delay_percentiles/curves_runs.csv
python3 run_contention.py --workers 54
echo '=== B3 NFD COMPLETE ==='
