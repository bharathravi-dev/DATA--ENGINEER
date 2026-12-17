#!/usr/bin/env bash
# Mini project: DAG tests, then operate the FoodRun daily pipeline on the local Airflow.
set -euo pipefail
cd "$(dirname "$0")"
source ./airflow_env.sh
python -m pytest -q tests
./start_airflow.sh
mkdir -p results work/logs
python mini_project.py > results/mini_project.txt 2> work/logs/mini_project.log
cat results/mini_project.txt
