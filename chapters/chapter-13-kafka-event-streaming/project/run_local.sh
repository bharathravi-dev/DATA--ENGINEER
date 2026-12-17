#!/usr/bin/env bash
# Chapter 13 mini project: order events -> Kafka -> consumer group with a crashing worker -> exact revenue table.
#   ./run_local.sh          (output also saved to results/mini_project.txt)
set -uo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
mkdir -p results work/logs
./kafka/start_cluster.sh | tail -1 || { echo "Kafka cluster did not start"; exit 1; }
"$PY" -u pipeline/order_events.py 2> work/logs/mini_project.err | tee results/mini_project.txt
echo "== tests ==" | tee -a results/mini_project.txt
"$PY" -m pytest -q tests 2>&1 | tail -3 | tee -a results/mini_project.txt
