#!/usr/bin/env bash
# Run the FoodRun mini lakehouse on your laptop: landing -> bronze -> silver -> gold.
# Needs Python 3 + PySpark 4 + Java 17. No Databricks account needed.
#
#   ./run_local.sh            # start fresh and run all steps
#
# Output is also saved to results/run_output.txt.
set -euo pipefail
cd "$(dirname "$0")"

# Spark 4 needs Java 17 or 21. Point JAVA_HOME at one if it isn't set already.
if [[ -z "${JAVA_HOME:-}" && -d /opt/homebrew/opt/openjdk@17 ]]; then
  export JAVA_HOME=/opt/homebrew/opt/openjdk@17
fi
export PYSPARK_PYTHON=python3

mkdir -p results
exec > >(grep --line-buffered -v -e "^WARNING" -e "^Using Spark" -e "NativeCodeLoader" -e "setLogLevel" -e "^Setting default log level" | tee results/run_output.txt) 2>&1

echo "== Step 0: start fresh =="
rm -rf data/landing lake
echo

echo "== Step 1: batch 1 lands (2026-03-01), then bronze picks it up =="
python3 generate_orders.py --batch 1
python3 local/01_bronze_ingest.py
echo

echo "== Step 2: run bronze AGAIN with no new files (expect added=0) =="
python3 local/01_bronze_ingest.py
echo

echo "== Step 3: batches 2 and 3 land (batch 3 has a NEW field, tip_amount) =="
python3 generate_orders.py --batch 2
python3 generate_orders.py --batch 3
python3 local/01_bronze_ingest.py
echo

echo "== Step 4: silver (clean, dedupe, enrich) =="
python3 local/02_silver_clean.py
echo

echo "== Step 5: gold (business tables) =="
python3 local/03_gold_aggregates.py
