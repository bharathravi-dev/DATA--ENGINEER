#!/usr/bin/env bash
# Runs every lab and saves its output to results/labs/. Lab 04 needs Docker for the pgvector part.
set -euo pipefail
cd "$(dirname "$0")"
export MLFLOW_DISABLE_TELEMETRY=true DO_NOT_TRACK=true
mkdir -p results/labs
for lab in labs/lab_*.py; do
  name=$(basename "$lab" .py)
  echo "== $name"
  python "$lab" > "results/labs/$name.txt" 2>&1 || { echo "FAILED: see results/labs/$name.txt"; exit 1; }
done
echo "all labs ran"
