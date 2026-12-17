#!/usr/bin/env bash
# Chapter 8 mini project: launch the FoodRun daily report with spark-submit, four ways.
# Needs pyspark 4 (pip install -r requirements.txt) and Java 17 or 21.
# Output is also saved to results/run_output.txt.
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
export PYSPARK_PYTHON="$PY" PYSPARK_DRIVER_PYTHON="$PY"
if [[ -z "${JAVA_HOME:-}" && -d /opt/homebrew/opt/openjdk@17 ]]; then export JAVA_HOME=/opt/homebrew/opt/openjdk@17; fi
# spark-submit ships with the pyspark pip package
SUBMIT="$("$PY" -c 'import pyspark, os; print(os.path.join(os.path.dirname(pyspark.__file__), "bin", "spark-submit"))')"
mkdir -p results
exec > >(grep --line-buffered -v -e WARN -e "^Using Spark" -e NativeCodeLoader -e setLogLevel -e "^Setting default log level" -e "Picked up" -e " INFO " -e "^\s*$" | tee results/run_output.txt) 2>&1

run() { echo; echo "== $1 =="; shift; "$SUBMIT" "$@"; }
COMMON=(--master "local[4]" --driver-memory 2g --conf spark.ui.showConsoleProgress=false --conf spark.sql.adaptive.enabled=false)

echo "== 0. make the input once: 1,000,000 orders as Parquet =="
"$PY" -u pipeline/make_data.py
run "1. DataFrame API, shuffle.partitions=8" "${COMMON[@]}" --conf spark.sql.shuffle.partitions=8 \
    pipeline/foodrun_daily_report.py --api df
run "2. RDD API (Python lambdas)" "${COMMON[@]}" pipeline/foodrun_daily_report.py --api rdd
run "3. DataFrame API, shuffle.partitions=200 (the default)" "${COMMON[@]}" --conf spark.sql.shuffle.partitions=200 \
    pipeline/foodrun_daily_report.py --api df
run "4. DataFrame API, shuffle.partitions=200 but AQE on" --master "local[4]" --driver-memory 2g \
    --conf spark.ui.showConsoleProgress=false --conf spark.sql.shuffle.partitions=200 --conf spark.sql.adaptive.enabled=true \
    pipeline/foodrun_daily_report.py --api df
echo; echo "Done."
