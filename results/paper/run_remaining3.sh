#!/bin/sh
# Third queue: fig:cache's LRU half, which the figure plots alongside the LU half.
cd "$(dirname "$0")"
export PREFACE_BIN="$PWD/bin/sim-v3"
while pgrep -f 'run_worlds.py|run_curves.py|run_caching.py|run_grid.py' > /dev/null; do sleep 60; done
python3 calibrate.py cache_lru --workers 50
python3 run_grid.py cache_lru --arms proposed fresh la --workers 50
echo "=== cache_lru done ==="
