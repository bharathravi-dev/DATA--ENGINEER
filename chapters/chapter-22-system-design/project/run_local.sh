#!/usr/bin/env bash
# Chapter 22: tests, design review of the sample design, checked solutions.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
python -m pytest -q tests | tee results/tests.txt
python design_review.py designs/foodrun_platform.md | tee results/design_review.txt
python solutions/solutions.py | tee results/solutions.txt
