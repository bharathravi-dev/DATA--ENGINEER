#!/usr/bin/env bash
# Tests, solution checks and the mini project.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
python -m pytest -q -p no:cacheprovider tests | tee results/tests.txt
python solutions/solutions.py | tee results/solutions.txt
python mini_project.py | tee results/mini_project.txt
