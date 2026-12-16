#!/usr/bin/env bash
# Stops the stack and deletes its data (Postgres, Kafka topics). The lake/ folder is kept.
set -euo pipefail
cd "$(dirname "$0")/.."
${DOCKER_COMPOSE:-docker compose} down -v
