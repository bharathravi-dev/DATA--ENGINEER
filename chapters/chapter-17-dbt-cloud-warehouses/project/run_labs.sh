#!/usr/bin/env bash
# Run all Chapter 17 labs and save outputs to results/labs/.
#   ./run_labs.sh       all labs          ./run_labs.sh 05    one lab
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results/labs work/logs
for lab in labs/lab_*.py; do
  name=$(basename "$lab" .py)
  [ -n "${1:-}" ] && [[ "$name" != lab_${1}_* ]] && continue
  echo "== $name"
  python "$lab" > "results/labs/$name.txt" 2> "work/logs/$name.log" || { echo "   FAILED, see work/logs/$name.log"; exit 1; }
done
echo "done: results/labs/"
