#!/bin/sh
# Queue the remaining phases behind the worlds sweep. They share one machine, so they run in
# sequence rather than competing for the same 50 cores.
cd "$(dirname "$0")"
export PREFACE_BIN="$PWD/bin/sim-v3"
while pgrep -f run_worlds.py > /dev/null; do sleep 60; done
echo "=== curves ==="; python3 run_curves.py --workers 50
echo "=== caching ==="; python3 run_caching.py --workers 50
echo "=== all done ==="
