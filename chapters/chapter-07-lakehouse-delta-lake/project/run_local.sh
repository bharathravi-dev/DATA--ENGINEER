#!/usr/bin/env bash
# Run the FoodRun mini lakehouse (Chapter 7 mini project) on your laptop.
# landing JSON -> bronze (append once) -> silver (MERGE, change feed on) -> gold (from the change feed)
# Needs Python 3.9+, the packages in requirements.txt and Java 17. No Databricks account needed.
#
#   ./run_local.sh                          # start fresh and run every step
#   PYTHON=/path/to/venv/bin/python ./run_local.sh
#
# Output is also saved to results/run_output.txt.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
export PYSPARK_PYTHON="$PY"
# Spark 4 needs Java 17 or 21. Point JAVA_HOME at one if it isn't set already.
if [[ -z "${JAVA_HOME:-}" && -d /opt/homebrew/opt/openjdk@17 ]]; then
  export JAVA_HOME=/opt/homebrew/opt/openjdk@17
fi

mkdir -p results
# Keep Spark's start-up chatter out of the output; real errors (tracebacks) still show.
exec > >(grep --line-buffered -v -e "WARN" -e "^Using Spark" -e "NativeCodeLoader" -e "setLogLevel" \
          -e "^Setting default log level" -e "^:: " -e "^\s*confs:" -e "^\s*found " -e "^\s*-----" \
          -e "^\s*|" -e "modules in use" -e "from central in" -e "artifacts copied" -e "^Ivy Default" -e "^The jars for" -e "^io.delta#" \
          -e "^downloading" -e "\[SUCCESSFUL" -e "^\s*$" | tee results/run_output.txt) 2>&1

step() { echo; echo "== $* =="; }

step "Step 0: start fresh"
rm -rf data/landing lake
echo "    deleted data/landing and lake"

step "Step 1: day 1 lands, then bronze -> silver -> gold"
"$PY" -u pipeline/generate_events.py --day 1
"$PY" -u pipeline/01_bronze.py
"$PY" -u pipeline/02_silver_merge.py
"$PY" -u pipeline/03_gold_cdf.py

step "Step 2: run everything AGAIN with no new data (expect nothing to change)"
"$PY" -u pipeline/01_bronze.py
"$PY" -u pipeline/02_silver_merge.py
"$PY" -u pipeline/03_gold_cdf.py

step "Step 3: day 2 lands (with late events and refunds for day 1)"
"$PY" -u pipeline/generate_events.py --day 2
"$PY" -u pipeline/01_bronze.py
"$PY" -u pipeline/02_silver_merge.py
"$PY" -u pipeline/03_gold_cdf.py

step "Step 4: day 3 lands"
"$PY" -u pipeline/generate_events.py --day 3
"$PY" -u pipeline/01_bronze.py
"$PY" -u pipeline/02_silver_merge.py
"$PY" -u pipeline/03_gold_cdf.py

step "Step 5: a buggy job breaks silver; RESTORE fixes it"
"$PY" -u pipeline/04_bad_write_and_restore.py

step "Step 6: maintenance (OPTIMIZE, VACUUM DRY RUN)"
"$PY" -u pipeline/05_maintenance.py

echo
echo "Done. Tables are in lake/. Delete lake/ and data/landing/ to start again."
