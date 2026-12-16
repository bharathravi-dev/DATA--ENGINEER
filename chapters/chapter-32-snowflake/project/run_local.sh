#!/usr/bin/env bash
# Runs every lab, the mini project, the solutions and the tests; saves outputs to results/.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
export PYTHONWARNINGS=ignore SNOWFLAKE_TELEMETRY_ENABLED=false
clean() { grep -vE "Falling back to parsing|Unsupported property|telemetry" || true; }
python common.py | tee results/data.txt
for lab in labs/lab_0*.py; do
  name=$(basename "$lab" .py)
  python "$lab" 2>&1 | clean > "results/$name.txt"; echo "ran $name"
done
python mini_project/foodrun_on_snowflake.py 2>&1 | clean | tee results/mini_project.txt
python solutions/solutions.py 2>&1 | clean > results/solutions_output.txt; tail -1 results/solutions_output.txt
python -m pytest -q -p no:warnings tests 2>&1 | tail -1 | tee results/tests.txt
