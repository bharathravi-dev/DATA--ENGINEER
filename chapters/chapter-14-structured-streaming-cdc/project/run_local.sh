#!/usr/bin/env bash
# Mini project end to end: start Kafka, run the tests, run the pipeline, save the output.
set -euo pipefail
cd "$(dirname "$0")"
./kafka.sh start
mkdir -p results work/logs
python -m pytest -q tests
python -m pipeline.foodrun_streaming > results/mini_project.txt 2> work/logs/mini_project.log
cat results/mini_project.txt
