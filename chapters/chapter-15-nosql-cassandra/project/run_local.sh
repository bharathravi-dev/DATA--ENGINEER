#!/usr/bin/env bash
# Mini project: start Cassandra (3 nodes; pass 1 for a single node), run the tests, run the pipeline.
set -euo pipefail
cd "$(dirname "$0")"
./cassandra/start_cluster.sh "${1:-3}"
mkdir -p results work/logs
python -m pytest -q tests
python -m pipeline.order_tracking > results/mini_project.txt 2> work/logs/mini_project.log
cat results/mini_project.txt
