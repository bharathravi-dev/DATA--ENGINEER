#!/usr/bin/env bash
# Mini project (needs the emulators) + tests (no emulators needed).
set -euo pipefail
cd "$(dirname "$0")"
./emulators.sh start
mkdir -p results
python mini_project.py | tee results/mini_project.txt
python -m pytest -q tests | tee results/tests.txt
