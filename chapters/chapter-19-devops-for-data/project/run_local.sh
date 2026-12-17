#!/usr/bin/env bash
# Tests + the release pipeline mini project (fresh emulator, stops at the prod approval gate, then approves).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
(cd app && python -m pytest -q -p no:cacheprovider) | tee results/tests_app.txt
python -m pytest -q -p no:cacheprovider tests | tee results/tests_tooling.txt
python solutions/solutions.py | tee results/solutions.txt
python release.py --fresh | tee results/release_gate.txt
APPROVE_PROD=yes python release.py | tee results/release_approved.txt
