"""Lesson 10: executors and concurrency controls. Six 3-second tasks: how long the run takes depends on the
executor's parallelism, the DAG's max_active_tasks, and pools."""
import time

import pendulum
from airflow.sdk import DAG, task

import foodrun_lib as lib

for dag_id, kwargs in [("l10_parallel", {}), ("l10_max_active_2", {"max_active_tasks": 2})]:
    with DAG(dag_id=dag_id, schedule=None, start_date=pendulum.datetime(2026, 3, 1, tz="UTC"), tags=["ch16", "lesson10"], **kwargs) as d:
        @task
        def work(i: int, dag_id=dag_id):
            t = time.time()
            time.sleep(3)
            lib.note(dag_id, f"task {i} ran {t % 100:6.1f} -> {time.time() % 100:6.1f}")
        work.expand(i=list(range(6)))
    globals()[dag_id] = d

with DAG(dag_id="l10_pool_1_slot", schedule=None, start_date=pendulum.datetime(2026, 3, 1, tz="UTC"), tags=["ch16", "lesson10"]) as pool_dag:
    @task(pool="warehouse_pool")          # created by the lab with 1 slot: only one task at a time touches the warehouse
    def work(i: int):
        time.sleep(3)
    work.expand(i=list(range(4)))
