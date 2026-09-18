#!/bin/sh
cd "$(dirname "$0")"
while pgrep -f 'run_curves.py|run_grid.py|run_worlds.py' > /dev/null; do sleep 30; done
export PREFACE_BIN="$PWD/bin/sim-v4"
python3 run_worlds.py --workers 50 && echo "=== budget1 populations done ==="
