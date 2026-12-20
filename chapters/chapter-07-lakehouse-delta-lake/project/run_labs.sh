#!/usr/bin/env bash
# Run every Chapter 7 lab and save each output to results/labs/<lab>.txt
#
#   ./run_labs.sh                 # all labs
#   ./run_labs.sh 06 10           # only labs 06 and 10
#   PYTHON=/path/to/venv/bin/python ./run_labs.sh
#
# Labs 01, 03, 04 and 14 need only pyarrow / fastavro / pyiceberg.
# The others start Spark with Delta Lake, so they need Java 17.
# Lab 21 starts Spark with the Iceberg runtime jar instead (downloaded on first run).
# Lab 12 writes ~10,000 tiny files on purpose; it takes a minute or two.
set -uo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
export PYSPARK_PYTHON="$PY"
if [[ -z "${JAVA_HOME:-}" && -d /opt/homebrew/opt/openjdk@17 ]]; then
  export JAVA_HOME=/opt/homebrew/opt/openjdk@17
fi
mkdir -p results/labs

failed=()
for lab in labs/lab_*.py; do
  name=$(basename "$lab" .py)          # e.g. lab_06_transaction_log
  num=${name:4:2}                      # e.g. 06
  if [[ $# -gt 0 && ! " $* " =~ " $num " ]]; then continue; fi
  echo "== $name =="
  start=$(date +%s)
  # Spark's JVM log goes to stderr; keep only Python errors from it.
  if "$PY" -u "$lab" 2> >(grep -v -e "WARN" -e "NativeCodeLoader" -e "setLogLevel" -e "^Setting default log level" \
        -e "^:: " -e "modules in use" -e "from central in" -e "^\s*confs:" -e "^\s*found " -e "artifacts copied" \
        -e "^Ivy Default" -e "^The jars for" -e "^\s*|" -e "^\s*-----" -e "^\s*$" >&2) \
        | tee "results/labs/$name.txt"; then
    echo "   ($(( $(date +%s) - start )) s)"
  else
    echo "   FAILED"; failed+=("$name")
  fi
done

echo
if [[ ${#failed[@]} -eq 0 ]]; then echo "All labs finished."; else echo "Failed: ${failed[*]}"; exit 1; fi
