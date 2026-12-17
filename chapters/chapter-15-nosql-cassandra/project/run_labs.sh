#!/usr/bin/env bash
# Run every Chapter 15 lab and save output to results/labs/. Starts a 3-node Cassandra cluster (Java 11/17+).
#   ./run_labs.sh          all labs        ./run_labs.sh 05     only lab 05 (MongoDB/Redis, no Cassandra needed)
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results/labs work/logs
ONLY="${1:-}"
if [ "$ONLY" != "05" ]; then ./cassandra/start_cluster.sh 3; fi
for lab in labs/lab_*.py; do
  name=$(basename "$lab" .py)
  [ -n "$ONLY" ] && [[ "$name" != lab_${ONLY}_* ]] && continue
  echo "== $name"
  python "$lab" > "results/labs/$name.txt" 2> "work/logs/$name.log" || { echo "   FAILED, see work/logs/$name.log"; exit 1; }
done
echo "done: results/labs/"
