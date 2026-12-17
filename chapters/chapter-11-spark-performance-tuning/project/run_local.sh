#!/usr/bin/env bash
# Chapter 11 mini project: baseline vs tuned daily report, measured from Spark's own metrics.
#   ./run_local.sh            (output also saved to results/mini_project.txt)
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
export PYSPARK_PYTHON="$PY"
if [[ -z "${JAVA_HOME:-}" && -d /opt/homebrew/opt/openjdk@17 ]]; then export JAVA_HOME=/opt/homebrew/opt/openjdk@17; fi
mkdir -p results
"$PY" pipeline/daily_report.py 2> >(grep -v -e WARN -e NativeCodeLoader -e "log level" -e "^\s*$" -e JAVA -e log4j >&2) | tee results/mini_project.txt
