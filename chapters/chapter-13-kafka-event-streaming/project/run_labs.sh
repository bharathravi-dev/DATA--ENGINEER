#!/usr/bin/env bash
# Run the Chapter 13 labs against the local 3-node Kafka cluster and save outputs to results/labs/<lab>.txt
#   ./run_labs.sh          # all labs (starts the cluster if needed; ~3 minutes)
#   ./run_labs.sh 04 06    # only labs 04 and 06
set -uo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
mkdir -p results/labs work/logs
./kafka/start_cluster.sh | tail -1 || { echo "Kafka cluster did not start"; exit 1; }
failed=()
for lab in labs/lab_*.py; do
  name=$(basename "$lab" .py); num=${name:4:2}
  if [[ $# -gt 0 && ! " $* " =~ " $num " ]]; then continue; fi
  echo "== $name =="
  if "$PY" -u "$lab" 2> "work/logs/$name.err" | tee "results/labs/$name.txt"; then :; else
    failed+=("$name"); echo "--- last lines of work/logs/$name.err ---"; tail -25 "work/logs/$name.err"; fi
done
echo "The cluster is still running; stop it with ./kafka/stop_cluster.sh"
if [[ ${#failed[@]} -eq 0 ]]; then echo "All labs finished."; else echo "Failed: ${failed[*]}"; exit 1; fi
