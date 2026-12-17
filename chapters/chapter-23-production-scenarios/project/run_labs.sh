#!/usr/bin/env bash
# Runs every Chapter 23 lab (Spark + Delta labs take 1-2 minutes each; about 12 minutes in total).
# Lab output goes to results/labs/; Spark/Ivy logs go to work/logs/. Run one lab: ./run_labs.sh 05
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results/labs work/logs
for lab in labs/lab_${1:-}*.py; do
  name=$(basename "$lab" .py)
  echo "== $name"
  python "$lab" > "results/labs/$name.txt" 2> "work/logs/$name.log" || { echo "FAILED: see work/logs/$name.log"; exit 1; }
done
echo "all labs ran"
