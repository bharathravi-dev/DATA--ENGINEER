#!/usr/bin/env bash
# Start Airflow 3 locally (scheduler, dag-processor, triggerer, api-server) with `airflow standalone`, in the background.
# UI: http://localhost:8080 (no login; local learning setup). Logs: work/airflow/standalone.log
set -euo pipefail
cd "$(dirname "$0")"
source ./airflow_env.sh
if [ -f work/airflow/standalone.pid ] && kill -0 "$(cat work/airflow/standalone.pid)" 2>/dev/null; then
  echo "Airflow already running (pid $(cat work/airflow/standalone.pid))"; exit 0
fi
[ -f "$AIRFLOW_HOME/airflow.db" ] || airflow db migrate > work/airflow/migrate.log 2>&1
nohup airflow standalone > work/airflow/standalone.log 2>&1 &
echo $! > work/airflow/standalone.pid
echo -n "Starting Airflow"
for _ in $(seq 1 60); do
  if curl -s localhost:8080/api/v2/monitor/health 2>/dev/null | grep -q '"dag_processor":{"status":"healthy"'; then
    echo " ready: http://localhost:8080"; exit 0; fi
  echo -n "."; sleep 2
done
echo " not healthy after 2 min, see work/airflow/standalone.log"; exit 1
