#!/usr/bin/env bash
# Stop all local Cassandra nodes. --clean also deletes their data.
set -uo pipefail
cd "$(dirname "$0")/.."
for pidf in work/node*/pid; do
  [ -f "$pidf" ] || continue
  pid=$(cat "$pidf"); kill "$pid" 2>/dev/null && echo "stopped $(dirname "$pidf") (pid $pid)"
  for _ in $(seq 1 30); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
  rm -f "$pidf"
done
if [ "${1:-}" = "--clean" ]; then rm -rf work/node*; echo "data deleted"; fi
