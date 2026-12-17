#!/usr/bin/env bash
# Runs every Chapter 22 lab and saves its output to results/labs/ (about 30 seconds).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results/labs
for lab in labs/lab_*.py; do
  name=$(basename "$lab" .py)
  echo "== $name"
  python "$lab" > "results/labs/$name.txt" 2>&1 || { echo "FAILED: see results/labs/$name.txt"; exit 1; }
done
echo "all labs ran"
