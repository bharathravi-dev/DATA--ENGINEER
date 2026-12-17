"""Lesson 08: retries with exponential backoff, failure/retry/success callbacks (stand-ins for Slack/email alerts),
execution_timeout, and a Deadline alert (Airflow 3.1+, the replacement for Airflow 2 SLAs)."""
from datetime import timedelta

import pendulum
from airflow.sdk import DAG, task

import foodrun_lib as lib

DAG_ID = "l08_retries_alerting"
COUNTER = lib.HOME / "l08_attempts.txt"


def on_retry(context):
    ti = context["ti"]
    lib.note(DAG_ID, f"ALERT(retry) {ti.task_id} try {ti.try_number} failed: {str(context.get('exception'))[:50]}")


def on_failure(context):
    ti = context["ti"]
    lib.note(DAG_ID, f"ALERT(failure) {ti.task_id} gave up after try {ti.try_number}: post to Slack/PagerDuty here")


def on_success(context):
    lib.note(DAG_ID, f"success callback: {context['ti'].task_id}")


with DAG(dag_id=DAG_ID, schedule=None, start_date=pendulum.datetime(2026, 3, 1, tz="UTC"), tags=["ch16", "lesson08"],
         default_args={"retries": 3, "retry_delay": timedelta(seconds=2), "retry_exponential_backoff": True,
                       "max_retry_delay": timedelta(seconds=20), "on_retry_callback": on_retry,
                       "on_failure_callback": on_failure}) as dag:

    @task(on_success_callback=on_success)
    def flaky_api_call():
        n = int(COUNTER.read_text()) + 1 if COUNTER.exists() else 1
        COUNTER.write_text(str(n))
        if n < 3:
            raise ConnectionError(f"partner API timeout (attempt {n})")
        lib.note(DAG_ID, f"flaky_api_call succeeded on attempt {n}")

    @task(retries=1)
    def always_fails():
        raise ValueError("bad input file: column 'amount' missing")

    @task(retries=0, execution_timeout=timedelta(seconds=3))
    def too_slow():
        import time
        time.sleep(10)

    flaky_api_call()
    always_fails()
    too_slow()
