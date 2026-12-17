"""Lesson 06: the TaskFlow API: @dag, @task, multiple_outputs, task groups, @task.bash, and mixing with classic operators."""
import pendulum
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.sdk import dag, task, task_group

import foodrun_lib as lib

DAG_ID = "l06_taskflow"


@dag(dag_id=DAG_ID, schedule=None, start_date=pendulum.datetime(2026, 3, 1, tz="UTC"), tags=["ch16", "lesson06"],
     default_args={"retries": 1, "retry_delay": pendulum.duration(seconds=5)})
def taskflow_demo():

    @task
    def extract(**ctx) -> list[dict]:
        paths = lib.make_landing(ctx["ds"], n_per_city=100)
        rows = [r for p in paths for r in lib.read_csv(p)]
        lib.note(DAG_ID, f"extract: {len(rows)} rows (passed to the next task as XCom)")
        return rows

    @task(multiple_outputs=True)
    def split(rows: list[dict]) -> dict:
        good, bad = lib.validate(rows, 50)
        return {"good": good, "bad_count": bad}                  # two XComs: 'good' and 'bad_count'

    @task_group(group_id="stats")
    def stats(good):
        @task
        def total(rows):
            return round(sum(r["amount"] for r in rows), 2)

        @task
        def per_city(rows):
            out = {}
            for r in rows:
                out[r["city"]] = out.get(r["city"], 0) + 1
            return out
        return {"total": total(good), "per_city": per_city(good)}

    @task.bash
    def bash_step(bad_count: int) -> str:
        return f"echo 'bash step sees bad_count={bad_count}'"     # the returned string is the command

    @task
    def report(s: dict, bad_count: int):
        lib.note(DAG_ID, f"report: total={s['total']} per_city={s['per_city']} rejected={bad_count}")

    parts = split(extract())
    s = stats(parts["good"])
    done = EmptyOperator(task_id="done")
    report(s, parts["bad_count"]) >> done
    bash_step(parts["bad_count"]) >> done


taskflow_demo()
