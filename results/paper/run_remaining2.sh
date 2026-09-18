#!/bin/sh
# Second queue: the two remaining fixed-lambda axes Section VII quotes numbers from.
cd "$(dirname "$0")"
export PREFACE_BIN="$PWD/bin/sim-v3"
while pgrep -f 'run_worlds.py|run_curves.py|run_caching.py' > /dev/null; do sleep 60; done
python3 run_grid.py skew gamma --workers 50
echo "=== skew/gamma done ==="
