#!/usr/bin/env bash
# Stops the stack and deletes its volumes (checkpoints, savepoints, Kafka data).
cd "$(dirname "$0")" && ${DOCKER_COMPOSE:-docker compose} down -v
