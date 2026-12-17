#!/usr/bin/env bash
# Chapter 27: tests (platform kit, policy gate, testing pyramid), the platform blueprint (mini project), solutions.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
python -m pytest -q -p no:cacheprovider tests | tee results/tests.txt
python mini_project.py | tee results/mini_project.txt
python solutions/solutions.py | tee results/solutions.txt
