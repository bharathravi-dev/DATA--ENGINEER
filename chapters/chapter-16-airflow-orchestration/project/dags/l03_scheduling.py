"""Lesson 03: schedules, start_date, catchup, and what logical date / data interval mean in Airflow 3.

Both DAGs run daily from 2026-03-01 to 2026-03-04 (end_date) with catchup=True, so unpausing creates exactly 4 runs.
  l03_catchup_trigger   schedule="@daily"  -> Airflow 3 default CronTriggerTimetable: logical date = the run time,
                                               data interval is a point (start == end)
  l03_catchup_interval  CronDataIntervalTimetable -> Airflow 2 style: the run for 03-01 starts after 03-01 ends,
                                               data interval = [03-01, 03-02)
"""
import pendulum
from airflow.sdk import DAG, CronDataIntervalTimetable, task

import foodrun_lib as lib

for dag_id, schedule in [("l03_catchup_trigger", "@daily"),
                         ("l03_catchup_interval", CronDataIntervalTimetable("0 0 * * *", timezone="UTC"))]:
    with DAG(dag_id=dag_id, schedule=schedule, catchup=True,
             start_date=pendulum.datetime(2026, 3, 1, tz="UTC"), end_date=pendulum.datetime(2026, 3, 4, tz="UTC"),
             max_active_runs=1, tags=["ch16", "lesson03"]) as d:

        @task
        def show(dag_id=dag_id, **ctx):
            lib.note(dag_id, f"run {ctx['run_id'][:30]:30s} ds={ctx['ds']} interval=[{ctx['data_interval_start']:%m-%d %H:%M}, "
                             f"{ctx['data_interval_end']:%m-%d %H:%M})")

        show()
    globals()[dag_id] = d

# Schedules you can write (parsed, never unpaused by the labs):
with DAG(dag_id="l03_schedule_examples_cron", schedule="30 6 * * 1-5", start_date=pendulum.datetime(2026, 3, 1, tz="Asia/Kolkata"),
         catchup=False, tags=["ch16", "lesson03"]) as cron_dag:           # 06:30 IST on weekdays
    task(lambda: None, task_id="noop")()
