#!/bin/sh
# Re-run the stock-NFD curve arms once the main campaign is done. Their delay column was an
# unpopulated accumulator (reported as 0.00) until sim-v4 measured it on the generic path;
# everything else about those runs was correct, and the PreFACE arm is bit-identical across the
# two binaries, so only these arms need repeating.
cd "$(dirname "$0")"
while pgrep -f 'run_all.sh|run_worlds.py|run_caching.py|run_grid.py|calibrate.py' > /dev/null; do sleep 60; done
export PREFACE_BIN="$PWD/bin/sim-v4"
python3 run_curves.py --workers 50 && echo "=== curves baselines re-run ==="
