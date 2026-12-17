"""Lesson 02: DAGs, tasks, operators, dependencies (>>, <<, chain, cross_downstream), trigger rules and branching."""
import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG, TriggerRule, chain, task

import foodrun_lib as lib

DAG_ID = "l02_dependencies_trigger_rules"


def extract(city, **context):
    if city == "Chennai":
        raise RuntimeError("Chennai export missing")          # a deliberate failure
    lib.note(DAG_ID, f"extract {city} ok")


with DAG(dag_id=DAG_ID, schedule=None, start_date=pendulum.datetime(2026, 3, 1, tz="UTC"), tags=["ch16", "lesson02"],
         default_args={"retries": 0}) as dag:
    start = EmptyOperator(task_id="start")
    extracts = [PythonOperator(task_id=f"extract_{c.lower()}", python_callable=extract, op_kwargs={"city": c})
                for c in lib.CITIES]
    load_all = BashOperator(task_id="load_all", bash_command="echo loading")                    # all_success (default)
    alert = PythonOperator(task_id="alert_on_failure", trigger_rule=TriggerRule.ONE_FAILED,
                           python_callable=lambda: lib.note(DAG_ID, "alert: at least one extract failed"))
    partial_report = PythonOperator(task_id="partial_report", trigger_rule=TriggerRule.NONE_FAILED_MIN_ONE_SUCCESS,
                                    python_callable=lambda: lib.note(DAG_ID, "partial report ran"))
    cleanup = PythonOperator(task_id="cleanup", trigger_rule=TriggerRule.ALL_DONE,
                             python_callable=lambda: lib.note(DAG_ID, "cleanup always runs"))

    start >> extracts                       # fan out
    extracts >> load_all                    # fan in
    extracts >> alert
    extracts >> cleanup
    load_all >> partial_report

    @task.branch
    def weekday_or_weekend(**context):
        day = context["logical_date"]
        branch = "weekend_promo" if day.weekday() >= 5 else "weekday_report"
        lib.note(DAG_ID, f"branch: {day:%a} -> {branch}")
        return branch

    weekend = EmptyOperator(task_id="weekend_promo")
    weekday = EmptyOperator(task_id="weekday_report")
    after = EmptyOperator(task_id="after_branch", trigger_rule=TriggerRule.NONE_FAILED_MIN_ONE_SUCCESS)
    chain(start, weekday_or_weekend(), [weekend, weekday], after)
