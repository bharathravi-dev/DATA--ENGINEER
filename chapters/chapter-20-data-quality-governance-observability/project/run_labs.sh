#!/usr/bin/env bash
# Run all Chapter 20 labs (about 30 seconds).   ./run_labs.sh      all labs     ./run_labs.sh 05   one lab
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results/labs work/logs
python -c "import common; common.generate()"
for lab in labs/lab_*.py; do
  name=$(basename "$lab" .py)
  [ -n "${1:-}" ] && [[ "$name" != lab_${1}_* ]] && continue
  echo "== $name"
  python "$lab" > "results/labs/$name.txt" 2> "work/logs/$name.log" || { echo "   FAILED, see work/logs/$name.log"; exit 1; }
done
echo "done: results/labs/"
