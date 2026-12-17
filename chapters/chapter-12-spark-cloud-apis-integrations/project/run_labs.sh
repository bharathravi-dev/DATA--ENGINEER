#!/usr/bin/env bash
# Run every Chapter 12 lab and save each output to results/labs/<lab>.txt
#   ./run_labs.sh          # all labs
#   ./run_labs.sh 05 08    # only labs 05 and 08
# Needs Python 3.9+, the packages in requirements.txt and Java 17 or 21.
# Spark's log output goes to work/logs/<lab>.err; it is shown only if a lab fails.
set -uo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
export PYSPARK_PYTHON="$PY"
if [[ -z "${JAVA_HOME:-}" && -d /opt/homebrew/opt/openjdk@17 ]]; then export JAVA_HOME=/opt/homebrew/opt/openjdk@17; fi
mkdir -p results/labs work/logs
failed=()
for lab in labs/lab_*.py; do
  name=$(basename "$lab" .py); num=${name:4:2}
  if [[ $# -gt 0 && ! " $* " =~ " $num " ]]; then continue; fi
  echo "== $name =="
  if "$PY" -u "$lab" 2> "work/logs/$name.err" | tee "results/labs/$name.txt"; then :; else
    failed+=("$name"); echo "--- last lines of work/logs/$name.err ---"; tail -25 "work/logs/$name.err"; fi
done
if [[ ${#failed[@]} -eq 0 ]]; then echo "All labs finished."; else echo "Failed: ${failed[*]}"; exit 1; fi
