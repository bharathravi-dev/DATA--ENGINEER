#!/usr/bin/env bash
# Runs the "more scenarios" labs (DuckDB, pandas, delta-rs; about 20 seconds) and saves output to results/more/.
# Extra packages: pip install -r requirements-more.txt
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results/more
for lab in labs/more_*.py; do
  name=$(basename "$lab" .py)
  echo "== $name"
  python "$lab" > "results/more/$name.txt" 2>&1 || { echo "FAILED: see results/more/$name.txt"; exit 1; }
done
echo "all more-scenario labs ran"
