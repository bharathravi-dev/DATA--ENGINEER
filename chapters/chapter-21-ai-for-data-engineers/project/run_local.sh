#!/usr/bin/env bash
# Chapter 21: tests, mini project and checked solutions. Lab 04 and the mini project use Docker (pgvector) when available.
set -euo pipefail
cd "$(dirname "$0")"
export MLFLOW_DISABLE_TELEMETRY=true DO_NOT_TRACK=true
mkdir -p results
python -m pytest -q tests | tee results/tests.txt
python mini_project.py | tee results/mini_project.txt
python solutions/solutions.py | tee results/solutions.txt
