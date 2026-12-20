# 02: DAGs, Tasks, Operators, Dependencies and Trigger Rules ⭐

> A DAG is a Python file that declares tasks and the order between them. This lesson builds one with fan-out, fan-in, a deliberately failing task, trigger rules and a branch, and reads every task's final state.

## What you'll learn
- DAG, task, operator, task instance, DAG run
- Dependencies: `>>`, `<<`, lists, `chain`, `cross_downstream`
- Trigger rules: what runs when something upstream fails
- Branching with `@task.branch`

**DAG:** [project/dags/l02_dependencies_trigger_rules.py](project/dags/l02_dependencies_trigger_rules.py) · **Lab:** [project/labs/lab_02_dags_tasks_dependencies.py](project/labs/lab_02_dags_tasks_dependencies.py) · output [results/labs/lab_02_dags_tasks_dependencies.txt](project/results/labs/lab_02_dags_tasks_dependencies.txt)

---

## 1. Vocabulary
| Term | Meaning |
|---|---|
| **DAG** | Directed acyclic graph of tasks + schedule + defaults. Defined in a `.py` file in the DAGs folder |
| **Operator** | A task template: `BashOperator`, `PythonOperator`, `SQLExecuteQueryOperator`, `DatabricksRunNowOperator`... |
| **Task** | An operator instance in a DAG (`task_id`) |
| **DAG run** | One execution of the DAG for a logical date |
| **Task instance (TI)** | One task in one DAG run, with a state and try number |
| **Sensor** | An operator that waits for a condition (lesson 05) |

## 2. The DAG
```python
with DAG(dag_id="l02_dependencies_trigger_rules", schedule=None, start_date=pendulum.datetime(2026, 3, 1, tz="UTC"),
         tags=["ch16", "lesson02"], default_args={"retries": 0}) as dag:
    start = EmptyOperator(task_id="start")
    extracts = [PythonOperator(task_id=f"extract_{c.lower()}", python_callable=extract, op_kwargs={"city": c}) for c in CITIES]
    load_all = BashOperator(task_id="load_all", bash_command="echo loading")                              # all_success
    alert = PythonOperator(task_id="alert_on_failure", trigger_rule=TriggerRule.ONE_FAILED, ...)
    partial_report = PythonOperator(task_id="partial_report", trigger_rule=TriggerRule.NONE_FAILED_MIN_ONE_SUCCESS, ...)
    cleanup = PythonOperator(task_id="cleanup", trigger_rule=TriggerRule.ALL_DONE, ...)
    start >> extracts                 # fan out
    extracts >> load_all              # fan in
    extracts >> alert; extracts >> cleanup; load_all >> partial_report
```
`a >> b` = b runs after a (`b << a` is the same). Lists fan out/in. `chain(a, b, [c, d], e)` builds long sequences; `cross_downstream([a, b], [c, d])` makes every left task upstream of every right task.

## 3. Lab: one extract fails (run on Saturday 2026-03-07)
```
extract_mumbai               success
extract_chennai              failed           <- raises RuntimeError
extract_pune                 success
load_all                     upstream_failed  <- all_success not met
partial_report               upstream_failed  <- its upstream (load_all) failed
alert_on_failure             success          <- one_failed
cleanup                      success          <- all_done
weekday_or_weekend           success          <- branch: Sat -> weekend_promo
weekday_report               skipped
weekend_promo                success
after_branch                 success          <- none_failed_min_one_success
run: failed                                   <- a DAG run fails if any leaf task fails
```
| Trigger rule | Runs when upstream tasks are... |
|---|---|
| `all_success` (default) | all succeeded |
| `all_failed` / `one_failed` / `one_success` | all failed / at least one failed / at least one succeeded |
| `all_done` | finished in any state (cleanup) |
| `none_failed` | none failed (skips OK) |
| `none_failed_min_one_success` | none failed and at least one succeeded (after a branch) |
| `all_skipped`, `always` | rarely needed |

**Branching:** a `@task.branch` returns the task_id(s) to follow; the others are **skipped**, and skips propagate downstream, so the join after a branch needs `none_failed_min_one_success`.

## 4. DAG file rules
- The file is parsed **every few seconds/minutes** by the dag-processor: no heavy work, API calls or DB queries at the top level (put them inside tasks).
- `start_date` fixed and in the past (never `datetime.now()`); `dag_id` unique; tags for ownership; `default_args` for retries/owner.
- One DAG file can define several DAGs (lessons 03, 09 do); keep helper code in modules (here `foodrun_lib.py`, listed in `.airflowignore`).
- The DAGs folder is on `sys.path` at runtime, so `import foodrun_lib` works there; tests must add it themselves (see `tests/conftest.py`).

## 5. Interview answer
> "A DAG declares tasks and dependencies; each run creates task instances with states. By default a task runs when all upstream tasks succeeded; trigger rules change that, e.g. one_failed for alerting, all_done for cleanup, none_failed_min_one_success after a branch because skipped branches would otherwise skip the join."

---

**Next:** [03: Scheduling, `start_date`, `catchup`, Cron and Timetables](03-scheduling-catchup.md)
