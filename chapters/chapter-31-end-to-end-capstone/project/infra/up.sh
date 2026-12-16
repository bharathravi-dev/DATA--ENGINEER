#!/usr/bin/env bash
# Starts Postgres, Kafka and Kafka Connect, then registers the Debezium connector.
set -euo pipefail
cd "$(dirname "$0")/.."
DC="${DOCKER_COMPOSE:-docker compose}"
./connect/get_debezium.sh
$DC up -d --wait
if ! curl -sf localhost:8083/connectors/foodrun-postgres >/dev/null; then
  curl -sf -X POST -H 'Content-Type: application/json' --data @connect/foodrun-postgres.json localhost:8083/connectors >/dev/null
fi
for i in $(seq 1 30); do
  state=$(curl -s localhost:8083/connectors/foodrun-postgres/status | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["connector"]["state"], *[t["state"] for t in d["tasks"]])' 2>/dev/null || true)
  [[ "$state" == "RUNNING RUNNING" ]] && break
  sleep 2
done
echo "debezium connector: ${state:-unknown}"
$DC ps --format 'table {{.Service}}\t{{.Status}}'
