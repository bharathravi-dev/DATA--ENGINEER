"""Lesson 09: backfills and idempotent tasks. Two DAGs load the same daily FoodRun files into DuckDB:
  l09_append     INSERT only                         -> re-running a day duplicates its rows
  l09_partition  DELETE the day's partition + INSERT  -> re-running a day gives the same result
The backfill only starts while the DAG is unpaused (Airflow 3.4 behaviour seen in the lab).
Both use the logical date ({{ ds }}) to decide WHICH day to load, never "today", so a backfill of March loads March.
"""
import pendulum
from airflow.sdk import DAG, task

import foodrun_lib as lib

for dag_id, mode in [("l09_append", "append"), ("l09_partition", "partition")]:
    with DAG(dag_id=dag_id, schedule="@daily", start_date=pendulum.datetime(2026, 3, 1, tz="UTC"),
             end_date=pendulum.datetime(2026, 3, 31, tz="UTC"), catchup=False,      # end_date: no runs for "today"
             max_active_runs=1, tags=["ch16", "lesson09"]) as d:

        @task
        def load_day(dag_id=dag_id, mode=mode, **ctx):
            day = ctx["ds"]
            rows = [dict(r, order_date=day) for p in lib.make_landing(day, n_per_city=100) for r in lib.read_csv(p)]
            table_rows = []
            if mode == "append":
                lib.load_append([dict(r, city=f"{r['city']}|{dag_id}") for r in rows])
            else:
                lib.load_partition(day, [dict(r, city=f"{r['city']}|{dag_id}") for r in rows])
            n = lib.query("SELECT count(*) FROM orders WHERE order_date = ? AND city LIKE ?", [day, f"%|{dag_id}"])[0][0]
            lib.note(dag_id, f"{ctx['run_id'][:22]:22s} loaded {day}: table now has {n} rows for that day")

        load_day()
    globals()[dag_id] = d
