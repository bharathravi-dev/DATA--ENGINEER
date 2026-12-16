#!/usr/bin/env bash
# Starts the emulators, runs every lab, the mini project, the solutions and the tests.
# Outputs go to results/. Set DOCKER="sudo docker" if needed.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
export PYTHONWARNINGS=ignore
clean() { grep -vE "^(WARNING|INFO)|RuntimeWarning: Connecting to Bigtable|_table_data_client = " || true; }
./emulators.sh up
python common.py | tee results/data.txt
for lab in labs/lab_0*.py; do
  name=$(basename "$lab" .py)
  python "$lab" 2>&1 | clean > "results/$name.txt"; echo "ran $name"
done
python mini_project/foodrun_on_gcp.py 2>&1 | clean | tee results/mini_project.txt | tail -1
python solutions/solutions.py 2>&1 | clean > results/solutions_output.txt; tail -1 results/solutions_output.txt
python -m pytest -q -p no:warnings tests 2>&1 | grep -E "passed|failed|error" | tail -1 | tee results/tests.txt
echo "leave the emulators running for more practice, or: ./emulators.sh down"
