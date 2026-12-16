#!/usr/bin/env bash
# Starts the stack, runs every lab, the mini project, the solutions and the tests; outputs in results/.
# DOCKER="sudo docker" DOCKER_COMPOSE="sudo docker compose" if your user can't run docker directly.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
export PYTHONWARNINGS=ignore DOCKER="${DOCKER:-docker}" DOCKER_COMPOSE="${DOCKER_COMPOSE:-docker compose}"
# PyFlink prints Java and Beam log lines to the terminal; keep only the lab's own output.
clean() { grep -vE "^Picked up|^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9:,]+ (INFO|WARN|ERROR|DEBUG)|^SLF4J|^WARNING|^\s+at |log4j" || true; }
infra/up.sh
python common.py | tee results/data.txt
for lab in labs/lab_0*.py; do
  name=$(basename "$lab" .py)
  python "$lab" 2>&1 | clean > "results/$name.txt"; echo "ran $name: $(tail -1 results/$name.txt | cut -c1-90)"
done
python mini_project/foodrun_live_ops.py 2>&1 | clean | tee results/mini_project.txt | tail -1
python solutions/solutions.py 2>&1 | clean > results/solutions_output.txt; tail -1 results/solutions_output.txt
python -m pytest -q -p no:warnings tests 2>&1 | grep -E "passed|failed|error" | tail -1 | tee results/tests.txt
echo "stack left running (Flink UI http://localhost:8081); stop it with: infra/down.sh"
