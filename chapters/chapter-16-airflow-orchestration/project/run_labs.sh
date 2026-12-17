#!/usr/bin/env bash
# Run all Chapter 16 labs against the local Airflow (started here) and save outputs to results/labs/.
#   ./run_labs.sh       all labs          ./run_labs.sh 09    one lab
set -euo pipefail
cd "$(dirname "$0")"
source ./airflow_env.sh
./start_airflow.sh
mkdir -p results/labs work/logs
for lab in labs/lab_*.py; do
  name=$(basename "$lab" .py)
  [ -n "${1:-}" ] && [[ "$name" != lab_${1}_* ]] && continue
  echo "== $name"
  python "$lab" > "results/labs/$name.txt" 2> "work/logs/$name.log" || { echo "   FAILED, see work/logs/$name.log"; exit 1; }
done
echo "done: results/labs/  (Airflow is still running: http://localhost:8080, ./stop_airflow.sh to stop)"
