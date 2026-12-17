#!/usr/bin/env bash
# Run every Chapter 11 lab and save each output to results/labs/<lab>.txt
#   ./run_labs.sh          # all labs
#   ./run_labs.sh 05 09    # only labs 05 and 09
# Needs Python 3.9+, pyspark 4 (pip install -r requirements.txt) and Java 17 or 21.
set -uo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
export PYSPARK_PYTHON="$PY"
if [[ -z "${JAVA_HOME:-}" && -d /opt/homebrew/opt/openjdk@17 ]]; then export JAVA_HOME=/opt/homebrew/opt/openjdk@17; fi
mkdir -p results/labs
failed=()
for lab in labs/lab_*.py; do
  name=$(basename "$lab" .py); num=${name:4:2}
  if [[ $# -gt 0 && ! " $* " =~ " $num " ]]; then continue; fi
  echo "== $name =="
  if "$PY" -u "$lab" 2> >(grep -v -e WARN -e NativeCodeLoader -e setLogLevel -e "^Setting default log level" -e "^\s*$" >&2) | tee "results/labs/$name.txt"; then :; else failed+=("$name"); fi
done
if [[ ${#failed[@]} -eq 0 ]]; then echo "All labs finished."; else echo "Failed: ${failed[*]}"; exit 1; fi
