#!/usr/bin/env bash
# Starts Kafka, the Flink cluster and Postgres, and waits until each answers.
set -euo pipefail
cd "$(dirname "$0")"
DC=${DOCKER_COMPOSE:-docker compose}
./jars.sh >/dev/null
$DC up -d
for i in $(seq 1 60); do
  if curl -sf localhost:8081/overview | grep -q '"taskmanagers":2' && \
     $DC exec -T kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:19092 --list >/dev/null 2>&1 && \
     $DC exec -T postgres pg_isready -U foodrun >/dev/null 2>&1; then
    echo "stack ready: Kafka localhost:9092, Flink UI http://localhost:8081, Postgres localhost:5433"; exit 0
  fi
  sleep 2
done
echo "stack did not become ready"; $DC ps; exit 1
