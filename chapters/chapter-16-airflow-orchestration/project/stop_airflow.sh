#!/usr/bin/env bash
# Stop the background Airflow started by start_airflow.sh (the standalone process and all its children).
# --clean also deletes its database, logs and FoodRun data.
set -uo pipefail
cd "$(dirname "$0")"
descendants() { local c; for c in $(pgrep -P "$1" 2>/dev/null); do echo "$c"; descendants "$c"; done; }
if [ -f work/airflow/standalone.pid ]; then
  pid=$(cat work/airflow/standalone.pid)
  all="$pid $(descendants "$pid" | tr '\n' ' ')"
  kill -TERM $all 2>/dev/null
  for _ in $(seq 1 15); do alive=0; for p in $all; do kill -0 "$p" 2>/dev/null && alive=1; done; [ $alive = 0 ] && break; sleep 1; done
  kill -KILL $all 2>/dev/null
  rm -f work/airflow/standalone.pid; echo "stopped Airflow (pid $pid and children)"
fi
if [ "${1:-}" = "--clean" ]; then rm -rf work/airflow work/foodrun; echo "deleted work/airflow and work/foodrun"; fi
