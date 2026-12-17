#!/usr/bin/env bash
# Chapter 24: DSA tests, timing lab, checked solutions, STAR check of the example story.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
python -m pytest -q tests | tee results/tests.txt
python labs/lab_01_complexity.py | tee results/lab_01_complexity.txt
python solutions/solutions.py | tee results/solutions.txt
python star_check.py behavioral/example_story_late_data.md | tee results/star_check.txt
