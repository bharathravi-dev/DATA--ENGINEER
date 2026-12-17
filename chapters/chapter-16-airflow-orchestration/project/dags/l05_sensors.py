"""Lesson 05: sensors. Three ways to wait for the same landing file:
  poke mode        holds a worker slot the whole time it waits
  reschedule mode  frees the slot between checks (state up_for_reschedule)
  deferrable       hands the wait to the triggerer process (state deferred): no worker slot, no process per sensor
"""
import pendulum
from airflow.providers.standard.sensors.filesystem import FileSensor
from airflow.sdk import DAG, task

import foodrun_lib as lib

DAG_ID = "l05_sensors"
FLAG = str(lib.LANDING / "{{ ds }}" / "_SUCCESS")

with DAG(dag_id=DAG_ID, schedule=None, start_date=pendulum.datetime(2026, 3, 1, tz="UTC"), tags=["ch16", "lesson05"],
         default_args={"retries": 0}) as dag:
    poke = FileSensor(task_id="wait_poke", filepath=FLAG, fs_conn_id="fs_default", mode="poke", poke_interval=3, timeout=120)
    resched = FileSensor(task_id="wait_reschedule", filepath=FLAG, fs_conn_id="fs_default", mode="reschedule",
                         poke_interval=5, timeout=120)
    deferred = FileSensor(task_id="wait_deferrable", filepath=FLAG, fs_conn_id="fs_default", deferrable=True,
                          poke_interval=3, timeout=120)
    gone = FileSensor(task_id="wait_times_out", filepath="/nonexistent/never", fs_conn_id="fs_default", mode="reschedule",
                      poke_interval=3, timeout=8, soft_fail=True)      # soft_fail: skipped instead of failed

    @task(trigger_rule="none_failed")
    def process(**ctx):
        lib.note(DAG_ID, f"landing for {ctx['ds']} is complete: processing")

    [poke, resched, deferred, gone] >> process()
