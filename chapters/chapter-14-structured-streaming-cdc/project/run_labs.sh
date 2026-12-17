#!/usr/bin/env bash
# Run every Chapter 14 lab and save its output to results/labs/. Needs Java 17+, the venv, and Kafka (started here).
set -euo pipefail
cd "$(dirname "$0")"
./kafka.sh start
mkdir -p results/labs work/logs
for lab in labs/lab_*.py; do
  name=$(basename "$lab" .py)
  echo "== $name"
  python "$lab" > "results/labs/$name.txt" 2> "work/logs/$name.log" || { echo "   FAILED, see work/logs/$name.log"; exit 1; }
done
echo "done: results/labs/"
