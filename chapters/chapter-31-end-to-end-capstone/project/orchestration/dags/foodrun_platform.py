"""FoodRun daily platform DAG (Airflow 3).

One DAG run per business day ({{ ds }}), at 06:00 IST, after the day has closed.
Each task calls the same entry point you run by hand (python -m pipeline.run --task X),
so local runs, backfills and Airflow behave identically.

- retries with exponential backoff for flaky I/O (Kafka, the API)
- no retries for dbt and quality: bad data won't fix itself; a human must look
- max_active_runs=1: days are processed in order (CDC state and incremental models assume it)
- catchup=True: a backfill is just `airflow dags backfill` over the missing dates
- on_failure_callback sends the same alert as the local runner
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

PROJECT = os.environ.get("FOODRUN_PROJECT", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
PY = os.environ.get("FOODRUN_PYTHON", "python")


def alert_on_failure(context) -> None:
    import sys
    sys.path.insert(0, PROJECT)
    from pipeline import alerts
    ti = context["task_instance"]
    alerts.send(f"FoodRun DAG failed at {ti.task_id} for {context['ds']}",
                {"dag": ti.dag_id, "task": ti.task_id, "try": ti.try_number, "log": ti.log_url})


def step(task_id: str, retries: int = 2, timeout_min: int = 30) -> BashOperator:
    return BashOperator(
        task_id=task_id,
        bash_command=f"cd {PROJECT} && {PY} -m pipeline.run --day {{{{ ds }}}} --task {task_id} "
                     f"--run-id {{{{ ds_nodash }}}}-airflow",
        retries=retries,
        retry_delay=timedelta(minutes=2),
        retry_exponential_backoff=True,
        execution_timeout=timedelta(minutes=timeout_min),
    )


with DAG(
    dag_id="foodrun_platform",
    description="CDC + clickstream + API -> Delta bronze/silver -> dbt marts -> checks -> dashboard",
    schedule="0 6 * * *",                      # 06:00 in the DAG's timezone
    start_date=datetime(2026, 12, 1),
    catchup=True,
    max_active_runs=1,
    default_args={"owner": "data-platform", "on_failure_callback": alert_on_failure},
    tags=["capstone", "foodrun"],
) as dag:
    bronze_kafka = step("bronze_kafka")
    bronze_api = step("bronze_api", retries=3)
    silver = step("silver")
    publish = step("publish")
    dbt_build = step("dbt_build", retries=0)
    quality = step("quality", retries=0)
    dashboard = step("dashboard")

    [bronze_kafka, bronze_api] >> silver >> publish >> dbt_build >> quality >> dashboard
