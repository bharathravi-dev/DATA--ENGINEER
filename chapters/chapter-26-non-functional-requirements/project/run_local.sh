#!/usr/bin/env bash
# Chapter 26: tests, the NFR scorecard (mini project), checked solutions.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
python -m pytest -q tests | tee results/tests.txt
python mini_project.py | tee results/mini_project.txt
python solutions/solutions.py | tee results/solutions.txt
