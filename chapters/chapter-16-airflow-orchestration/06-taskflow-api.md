# 06: The TaskFlow API (`@dag`, `@task`)

> TaskFlow is the modern way to write Python-heavy DAGs: plain functions decorated with `@task`, where return values become XComs and function calls define dependencies. Less boilerplate than `PythonOperator` plus `xcom_pull`.

## What you'll learn
- `@dag` and `@task`, passing data by return value
- `multiple_outputs`, task groups, `@task.bash` and other decorators
- Mixing TaskFlow with classic operators

**DAG:** [project/dags/l06_taskflow.py](project/dags/l06_taskflow.py) · **Lab:** [project/labs/lab_06_taskflow.py](project/labs/lab_06_taskflow.py) · output [results/labs/lab_06_taskflow.txt](project/results/labs/lab_06_taskflow.txt)

---

## 1. The DAG (shortened)
```python
@dag(dag_id="l06_taskflow", schedule=None, start_date=pendulum.datetime(2026, 3, 1, tz="UTC"), default_args={"retries": 1})
def taskflow_demo():
    @task
    def extract(**ctx) -> list[dict]: ...                       # context via **ctx (or get_current_context())

    @task(multiple_outputs=True)
    def split(rows) -> dict:
        good, bad = lib.validate(rows, 50)
        return {"good": good, "bad_count": bad}                 # two XComs

    @task_group(group_id="stats")
    def stats(good):
        @task
        def total(rows): ...
        @task
        def per_city(rows): ...
        return {"total": total(good), "per_city": per_city(good)}

    @task.bash
    def bash_step(bad_count: int) -> str:
        return f"echo 'bash step sees bad_count={bad_count}'"   # returned string = command to run

    parts = split(extract())
    report(stats(parts["good"]), parts["bad_count"]) >> EmptyOperator(task_id="done")
taskflow_demo()
```
```
extract, split, stats.total, stats.per_city, bash_step, report, done: all success
extract: 300 rows (passed to the next task as XCom)
report: total=229411.3 per_city={'Pune': 98, 'Chennai': 99, 'Mumbai': 97} rejected=6
XCom keys pushed by split (multiple_outputs=True): ['bad_count', 'good', 'return_value']
```
(Passing 300 rows through XCom is fine for a lab; for real volumes pass a file path.)

## 2. Useful decorators
| Decorator | Runs |
|---|---|
| `@task` | Python in the worker |
| `@task.bash` | The returned shell command |
| `@task.virtualenv` / `@task.external_python` | In an isolated Python env (dependency conflicts) |
| `@task.docker` / `@task.kubernetes` | In a container (providers) |
| `@task.branch`, `@task.short_circuit` | Branching / stop downstream if False |
| `@task.sensor` | A Python sensor |
| `@task_group` | Groups tasks visually and by id prefix (`stats.total`); replaces SubDAGs |

## 3. Mixing styles
TaskFlow outputs (`XComArg`) can be passed into classic operators' templated fields, and `>>` works between both. Keep business logic in importable modules so it's unit-testable without Airflow (as `foodrun_lib.py` is).

## 4. Interview answer
> "TaskFlow turns Python functions into tasks; return values become XComs and calling one task with another's output creates the dependency. It reduces boilerplate, supports multiple_outputs, task groups and decorators like task.bash or task.virtualenv, and mixes freely with classic operators."

---

**Next:** [07: Dynamic Task Mapping](07-dynamic-task-mapping.md)
