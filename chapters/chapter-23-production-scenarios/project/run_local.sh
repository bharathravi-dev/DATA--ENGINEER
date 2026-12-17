#!/usr/bin/env bash
# Chapter 23: tests (fast ones by default; pass --all to include the Spark smoke test) and checked solutions.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
if [[ "${1:-}" == "--all" ]]; then python -m pytest -q tests | tee results/tests.txt
else python -m pytest -q -m "not spark" tests | tee results/tests.txt; fi
python solutions/solutions.py | tee results/solutions.txt
