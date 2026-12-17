#!/usr/bin/env bash
# Mini project + tests. Output: results/mini_project.txt, results/tests.txt
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
python mini_project.py | tee results/mini_project.txt
python -m pytest -q tests | tee results/tests.txt
