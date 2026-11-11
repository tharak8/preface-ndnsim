#!/bin/bash
# tab:worlds energy-matched per (world, configuration): recalibrate and rerun the eight
# non-nominal configurations on sim-v8 (PrefaceStrategy rows are byte-identical to sim-v7).
set -ex
cd "$(dirname "$0")"
until grep -q "B3 NFD COMPLETE" b3_nfd.log; do sleep 30; done
export PREFACE_BIN=$PWD/bin/sim-v8/ns3.35-ndn-preface-simulation-optimized
python3 run_worlds.py --workers 54
echo '=== B4 WORLDS COMPLETE ==='
