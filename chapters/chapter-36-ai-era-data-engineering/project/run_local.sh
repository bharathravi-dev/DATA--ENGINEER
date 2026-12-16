#!/usr/bin/env bash
# Run every Chapter 36 lab, the mini project, the solutions and the tests. No API key needed.
set -euo pipefail
cd "$(dirname "$0")"
PY=${PY:-python3}
if [ ! -d .venv ]; then
  "$PY" -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi
for lab in labs/lab_0*.py; do
  echo "=== $lab"
  .venv/bin/python "$lab" > /dev/null
done
echo "=== mini project"
.venv/bin/python mini_project/foodrun_review_insights.py | tail -9
echo "=== solutions"
.venv/bin/python solutions/solutions.py | tail -1
echo "=== tests"
.venv/bin/python -m pytest
echo "Outputs are in results/"
