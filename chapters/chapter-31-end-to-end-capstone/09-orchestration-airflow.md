# 09: Orchestration with Airflow

> One DAG, seven tasks, run daily at 06:00 IST. Each task calls the same command you run by hand, so a local run, a backfill and a scheduled run behave identically.

**Code:** [project/orchestration/dags/foodrun_platform.py](project/orchestration/dags/foodrun_platform.py), the runner: [project/pipeline/run.py](project/pipeline/run.py).

---

## 1. The DAG
```
bronze_kafka ┐
             ├─► silver ─► publish ─► dbt_build ─► quality ─► dashboard
bronze_api ──┘
```
```python
def step(task_id, retries=2):
    return BashOperator(task_id=task_id,
        bash_command=f"cd {PROJECT} && {PY} -m pipeline.run --day {{{{ ds }}}} --task {task_id}",
        retries=retries, retry_delay=timedelta(minutes=2), retry_exponential_backoff=True,
        execution_timeout=timedelta(minutes=30))
```
| Setting | Value | Why |
|---|---|---|
| `schedule` | `0 6 * * *` | After the business day closes |
| `max_active_runs` | 1 | Days in order: CDC state and incremental models assume it |
| `catchup` | True | Missed days run automatically; backfill is the same mechanism |
| Retries | 2–3 for I/O tasks, **0 for `dbt_build` and `quality`** | A flaky network heals; bad data doesn't |
| `on_failure_callback` | `alerts.send(...)` | Same alert as the local runner |
| `{{ ds }}` | Logical date = business day | Every task is parameterised by the day, never by "now" |

## 2. A real run
`airflow dags test foodrun_platform 2026-12-09` (Airflow 3.4.1), from [results/airflow_dags_test.txt](project/results/airflow_dags_test.txt):
```
tasks run: 'bronze_api' 'bronze_kafka' 'silver' 'publish' 'dbt_build' 'quality' 'dashboard'
tasks succeeded: 7
PASS  reconcile orders with Postgres   2026-12-09: source 142 orders / ₹85,834.23; warehouse 142 / ₹85,834.23
...
DagRun Finished: dag_id=foodrun_platform, logical_date=2026-12-09 00:00:00+00:00, run_duration=99.667908, state=success
```
The first attempt failed at `dbt_build` because the Airflow worker couldn't find `dbt` on its PATH; the callback sent an alert. The fix (call the `dbt` next to the task's Python) is in `run.py`. That's a classic "works on my machine" orchestration bug.

## 3. Same command everywhere
```bash
python -m pipeline.run --day 2026-12-07                    # whole day locally
python -m pipeline.run --day 2026-12-07 --task silver      # one task (what Airflow calls)
airflow dags backfill foodrun_platform -s 2026-12-01 -e 2026-12-07
```
The local runner adds the same retries, timing log (`lake/_runs/<run_id>.jsonl`) and alerting, so you can debug without Airflow.

## 4. Idempotency, task by task
| Task | Why a rerun is safe |
|---|---|
| bronze_kafka | Checkpointed offsets; Delta batch ids |
| bronze_api | Watermark moves only after the write; overlap deduped in silver |
| silver | MERGE with LSN guards; insert-if-new for events |
| publish | Writes to a temp folder, then swaps |
| dbt_build | Tables rebuilt; incremental uses `delete+insert` |
| quality | Deletes that day's results before inserting |
| dashboard | Overwrites the file |

## 5. Run it yourself
[orchestration/README.md](project/orchestration/README.md): Airflow in its own venv (with the official constraints file), `FOODRUN_PYTHON` pointing at the capstone venv, then `airflow dags test` or `airflow standalone`.

## Check yourself
1. Why are `dbt_build` and `quality` not retried?
2. What breaks if two days run at the same time?
3. Why does every task take `--day` instead of using today's date?

---

**Next:** [10: Serving: the Operations Dashboard](10-serving-ops-dashboard.md)
