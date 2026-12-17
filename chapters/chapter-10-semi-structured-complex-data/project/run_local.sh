#!/usr/bin/env bash
# Chapter 10 mini project: write nested event files, run the ETL, run the tests.
#   ./run_local.sh            (output also saved to results/mini_project.txt)
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
export PYSPARK_PYTHON="$PY"
if [[ -z "${JAVA_HOME:-}" && -d /opt/homebrew/opt/openjdk@17 ]]; then export JAVA_HOME=/opt/homebrew/opt/openjdk@17; fi
mkdir -p results
{
  echo "### 1. write landing files"
  "$PY" pipeline/make_events.py
  echo
  echo "### 2. run the ETL"
  "$PY" pipeline/foodrun_events_etl.py 2> >(grep -v -e WARN -e NativeCodeLoader -e "log level" -e "^\s*$" >&2)
  echo "### 3. unit tests"
  "$PY" -m pytest -q tests 2>/dev/null | tail -1
} | tee results/mini_project.txt
