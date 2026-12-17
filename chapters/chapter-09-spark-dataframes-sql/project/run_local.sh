#!/usr/bin/env bash
# Chapter 9 mini project: make landing files, run the FoodRun ETL, run the unit tests.
#   ./run_local.sh            (output also saved to results/mini_project.txt)
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
export PYSPARK_PYTHON="$PY"
if [[ -z "${JAVA_HOME:-}" && -d /opt/homebrew/opt/openjdk@17 ]]; then export JAVA_HOME=/opt/homebrew/opt/openjdk@17; fi
mkdir -p results
{
  echo "### 1. make landing files"
  "$PY" pipeline/make_landing.py
  echo
  echo "### 2. run the ETL"
  "$PY" pipeline/foodrun_etl.py 2> >(grep -v -e WARN -e NativeCodeLoader -e "log level" -e "^\s*$" >&2)
  echo "### 3. output folders"
  find output -maxdepth 2 -type d | sort
  echo
  echo "### 4. unit tests"
  "$PY" -m pytest -q tests 2>&1 | tail -1
} | tee results/mini_project.txt
