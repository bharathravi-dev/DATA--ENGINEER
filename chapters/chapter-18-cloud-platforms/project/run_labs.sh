#!/usr/bin/env bash
# Start the emulators and run all Chapter 18 labs; outputs go to results/labs/.
#   ./run_labs.sh       all labs          ./run_labs.sh 04    one lab
set -euo pipefail
cd "$(dirname "$0")"
./emulators.sh start
mkdir -p results/labs work/logs
for lab in labs/lab_*.py; do
  name=$(basename "$lab" .py)
  [ -n "${1:-}" ] && [[ "$name" != lab_${1}_* ]] && continue
  echo "== $name"
  python "$lab" > "results/labs/$name.txt" 2> "work/logs/$name.log" || { echo "   FAILED, see work/logs/$name.log"; exit 1; }
done
echo "done: results/labs/  (emulators still running: ./emulators.sh stop)"
