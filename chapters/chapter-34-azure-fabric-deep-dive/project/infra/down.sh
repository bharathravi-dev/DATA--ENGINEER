#!/usr/bin/env bash
cd "$(dirname "$0")"
${DOCKER_COMPOSE:-docker compose} down -v
