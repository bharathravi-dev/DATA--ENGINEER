# source this file: sets up a self-contained Airflow in project/work/airflow with DAGs from project/dags
P="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
export AIRFLOW_HOME="$P/work/airflow"
export AIRFLOW__CORE__DAGS_FOLDER="$P/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_ALL_ADMINS=True     # local learning only: no login
export AIRFLOW__DAG_PROCESSOR__REFRESH_INTERVAL=5
export AIRFLOW__DAG_PROCESSOR__MIN_FILE_PROCESS_INTERVAL=5
export AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=True
export AIRFLOW__API__PORT=8080
export FOODRUN_HOME="$P/work/foodrun"                          # landing files, DuckDB warehouse, lab notes
# Variables and Connections from environment variables (lesson 04)
export AIRFLOW_VAR_FOODRUN_CITIES='["Pune", "Chennai", "Mumbai"]'
export AIRFLOW_VAR_MIN_ORDER_AMOUNT=50
export AIRFLOW_CONN_FOODRUN_WAREHOUSE="duckdb://$P/work/foodrun/warehouse.duckdb"
mkdir -p "$AIRFLOW_HOME" "$FOODRUN_HOME"
export AIRFLOW_CONN_FS_DEFAULT='{"conn_type": "fs", "extra": {"path": "/"}}'
