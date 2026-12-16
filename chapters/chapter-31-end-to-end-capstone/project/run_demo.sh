#!/usr/bin/env bash
# Runs the whole platform for N business days starting 2026-12-01 (default 7):
# for each day the "app" writes to Postgres and Kafka, then the pipeline runs.
# Needs the stack: ./infra/up.sh first.
set -euo pipefail
cd "$(dirname "$0")"
DAYS="${1:-7}"
mkdir -p results
if ! curl -sf http://127.0.0.1:8800/health >/dev/null; then
  nohup python source/ratings_api.py --port 8800 > results/ratings_api.log 2>&1 &
  sleep 2
fi
: > results/demo_run.txt
for i in $(seq 1 "$DAYS"); do
  day=$(python -c "import datetime as d; print(d.date(2026,12,1) + d.timedelta(days=$i - 1))")
  echo "== business day $day" | tee -a results/demo_run.txt
  python -m pipeline.run --day "$day" --simulate 2>&1 | grep -E "^\[|PASS|FAIL|WARN  |ALERT|sent |'orders'" | tee -a results/demo_run.txt
done
python -m pytest -q -p no:warnings -m e2e tests | tail -1 | tee -a results/demo_run.txt
echo "dashboard: results/foodrun_ops_dashboard.html"
