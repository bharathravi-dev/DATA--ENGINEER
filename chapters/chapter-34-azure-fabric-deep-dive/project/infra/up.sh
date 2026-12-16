#!/usr/bin/env bash
# Start the local Azure stand-ins and wait until each answers. DOCKER_COMPOSE="sudo docker compose" if needed.
set -euo pipefail
cd "$(dirname "$0")"
DC="${DOCKER_COMPOSE:-docker compose}"
$DC up -d
echo -n "waiting"
for i in $(seq 1 120); do
  ok=0
  $DC logs eventhubs 2>&1 | grep -q "Successfully Up" && ok=$((ok+1))
  curl -s -o /dev/null -X POST -H "Content-Type: application/json" -d '{"csl":"print 1"}' http://localhost:8080/v1/rest/query && ok=$((ok+1))
  $DC logs sqlserver 2>&1 | grep -q "Recovery is complete" && ok=$((ok+1))
  curl -s -o /dev/null http://127.0.0.1:10000/ && ok=$((ok+1))
  if [ "$ok" = 4 ]; then echo; echo "up: azurite :10000  eventhubs :5672  kusto :8080  sqlserver :1433"; exit 0; fi
  echo -n "."; sleep 2
done
echo; echo "not all services came up; see: $DC logs"; exit 1
