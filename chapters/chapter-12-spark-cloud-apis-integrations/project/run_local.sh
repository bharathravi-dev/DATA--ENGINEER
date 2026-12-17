#!/usr/bin/env bash
# Chapter 12 mini project: partner API + orders DB -> Delta, three runs (day 1, day 2, day 2 re-run), then the tests.
#   ./run_local.sh            (output also saved to results/mini_project.txt)
set -uo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
export PYSPARK_PYTHON="$PY"
if [[ -z "${JAVA_HOME:-}" && -d /opt/homebrew/opt/openjdk@17 ]]; then export JAVA_HOME=/opt/homebrew/opt/openjdk@17; fi
mkdir -p results work/logs
if ! "$PY" -u pipeline/foodrun_integrations.py 2> work/logs/mini_project.err | tee results/mini_project.txt; then
  echo "--- pipeline failed, last lines of work/logs/mini_project.err ---"; tail -25 work/logs/mini_project.err; exit 1
fi
echo "== tests ==" | tee -a results/mini_project.txt
"$PY" -m pytest -q tests 2>&1 | tail -3 | tee -a results/mini_project.txt
