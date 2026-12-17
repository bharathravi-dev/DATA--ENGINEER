#!/usr/bin/env bash
# Stop the local Kafka nodes started by start_cluster.sh. Add --clean to also delete all Kafka data.
set -uo pipefail
cd "$(dirname "$0")/.."
DATA="$PWD/work/kafka-data"
for id in 1 2 3; do
  pidf="$DATA/node$id.pid"
  if [[ -f "$pidf" ]]; then kill "$(cat "$pidf")" 2>/dev/null && echo "stopped node $id"; rm -f "$pidf"; fi
done
sleep 3
if [[ "${1:-}" == "--clean" ]]; then rm -rf "$DATA" && echo "deleted $DATA"; fi
