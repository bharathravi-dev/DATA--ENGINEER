#!/usr/bin/env bash
# Starts the stack, runs every lab, the mini project, the solutions and the tests; outputs in results/.
# DOCKER_COMPOSE="sudo docker compose" if your user can't run docker directly. Java 17+ for labs 04 and 18 (Spark).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
export PYTHONWARNINGS=ignore
clean() { grep -vE "^(WARN|WARNING)|^Picked up|^[0-9]{2}\/[0-9]{2}\/[0-9]{2} |added as a dependency|from central in|^\s*\||^Setting default|ivy|^\s*::|confs:|artifacts copied|log4j|setLogLevel|:: |resolving|found |downloading|^\s*-+$|\| +(conf|default|number)|Deprecat|UserWarning|^\s+[a-z_]+ = |to_arrow_table" || true; }
infra/up.sh
python common.py | tee results/data.txt
for lab in labs/lab_*.py; do
  name=$(basename "$lab" .py)
  python "$lab" 2>&1 | clean > "results/$name.txt"; echo "ran $name"
done
python mini_project/foodrun_on_fabric.py 2>&1 | clean | tee results/mini_project.txt | tail -1
python solutions/solutions.py 2>&1 | clean > results/solutions_output.txt; tail -1 results/solutions_output.txt
python -m pytest -q -p no:warnings tests 2>&1 | grep -E "passed|failed|error" | tail -1 | tee results/tests.txt
echo "stack left running for practice; stop it with: infra/down.sh"
