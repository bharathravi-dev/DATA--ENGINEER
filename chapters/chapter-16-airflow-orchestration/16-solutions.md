# 16: Solutions

> Behaviour marked ✅ seen in the labs (Airflow 3.4.1, 2026-12-15); ⚠️ NOT RUN = reasoning only.

## A. Basics
**1.** Scheduler down: no new runs, nothing gets queued (running tasks may finish). Dag-processor down: DAG file changes aren't picked up (existing serialized DAGs still run). Triggerer down: deferred tasks never resume (sensors stuck in `deferred`). Api-server down: no UI/REST, and in Airflow 3 workers can't report through the Task Execution API, so tasks fail. Metadata DB down: everything stops.

**2.**
```python
with DAG("ex02_etl", schedule=None, start_date=pendulum.datetime(2026, 3, 1, tz="UTC")) as dag:
    extract, transform, load_pg, load_s3, notify = [EmptyOperator(task_id=t) for t in
                                                   ["extract", "transform", "load_pg", "load_s3", "notify"]]
    cleanup = EmptyOperator(task_id="cleanup", trigger_rule="all_done")
    alert = EmptyOperator(task_id="alert", trigger_rule="one_failed")
    extract >> transform >> [load_pg, load_s3] >> notify
    [load_pg, load_s3] >> alert
    notify >> cleanup
```
(EmptyOperators never fail; replace one with a failing PythonOperator to see `alert` run, as in ✅ lab 02.)

**3.** `datetime.now()` start date moves on every parse, so the next run is never due (or behaves unpredictably). Top-level `requests.get` runs on every parse (every few seconds), slows parsing and hammers the API: move it into a task. Duplicate `dag_id`: one DAG silently replaces the other (and shows an import warning/error).

**4.** The join is skipped: the non-chosen branch is skipped, and with `all_success` a skipped upstream skips the join. Use `none_failed_min_one_success` (✅ lab 02 `after_branch`).

## B. Scheduling
**5.** `*/10 * * * *` · `15 7 * * 1-5` · `0 1 1 * *` · `0 0 * * 0`.

**6.** ⚠️ NOT RUN at this scale, behaviour as in ✅ lab 03. CronTriggerTimetable: one run per day at 00:00 from 2026-01-01 through 2026-03-15 (the 00:00 slot on 03-15 has passed): 31 + 28 + 15 = **74 runs**, logical dates 01-01 … 03-15, each with an empty interval. CronDataIntervalTimetable: runs only for **finished** intervals [01-01,01-02) … [03-14,03-15): **73 runs**, logical dates 01-01 … 03-14.

**7.** (a) `{{ macros.ds_add(ds, -1) }}` (logical date = run time). (b) `{{ ds }}` or `{{ data_interval_start | ds }}`.

**8.** The scheduler computes run slots from it; a moving start date means no slot is ever "due" in a stable way, and catchup/backfill ranges become meaningless.

## C. XComs, Variables, Connections, sensors
**9.** It would be serialized into the metadata DB: very slow, may hit size limits, bloats the DB (or uses lots of object storage with an XCom backend). Write it to object storage/a table (partitioned by `ds`) and return the path.

**10.**
```bash
export AIRFLOW_CONN_FOODRUN_PG='postgresql://etl_user:secret@pg.internal:5432/foodrun'
```
```python
@task
def check():
    from airflow.providers.postgres.hooks.postgres import PostgresHook
    return PostgresHook(postgres_conn_id="foodrun_pg").get_first("SELECT count(*) FROM orders")[0]
```
Production: a secrets backend (AWS Secrets Manager, GCP Secret Manager, Azure Key Vault, Vault) referenced in `[secrets]`. ⚠️ NOT RUN (Postgres provider not installed here).

**11.** `bash_command` ending in `.sh` is treated as a Jinja template **file** to load (✅ same failure in lab 04 with `.bash`), and it isn't found relative to the DAG folder / `template_searchpath`. Fixes: add a trailing space (`"bash scripts/run.sh "`), set `template_searchpath` so the file is found (it's then rendered as a template), or use an absolute path plus a space.

**12.** 250 sensors hold 250 worker slots for hours: other tasks queue, the pipeline stalls. Fixes: `deferrable=True` (triggerer, ✅ lab 05 `deferred`), or `mode="reschedule"`; better still, an asset/event from the producer, or an S3 event → API trigger. Always set `timeout`.

## D. TaskFlow, mapping, retries
**13.**
```python
@task
def count_orders(ds=None) -> int: return 146
@task
def report(n: int): print(n)
report(count_orders())
```
**14.** Map over **batches**: `list_files` returns 30 lists of 100 paths; `process_batch.expand(paths=batches)` with `max_active_tis_per_dag=10` (or a pool with 10 slots) on the mapped task. 30 instances instead of 3,000, at most 10 concurrent.

**15.** (a) yes, with backoff and a timeout; (b) no, the data won't change; (c) not until it's idempotent (a retry after a partial insert duplicates); (d) yes if triggering is idempotent or the operator waits on the same run; check what a retry does (a second job run).

**16.** Deadline Alerts on the DAG (Airflow 3.1+). Plus freshness checks on the output tables (e.g. dbt source freshness, a quality-check DAG, Ch 20) and alerts from the dashboard/semantic layer.

## E. Backfills, executors, assets
**17.**
```sql
-- run for logical date {{ ds }}; the partition comes from the run, not CURRENT_DATE
DELETE FROM gold.daily_revenue WHERE order_date = '{{ ds }}';
INSERT INTO gold.daily_revenue SELECT order_date, sum(amount) FROM silver.orders WHERE order_date = '{{ ds }}' GROUP BY 1;
-- in one transaction, or MERGE / INSERT OVERWRITE PARTITION / Delta replaceWhere
```
**18.** `airflow backfill create --dag-id foodrun_daily_orders --from-date 2026-03-01 --to-date 2026-03-31 --reprocess-behavior failed --max-active-runs 4` (✅ the same request via REST in the mini project; DAG must be unpaused).

**19.** `parallelism` reached; DAG `max_active_tasks` or `max_active_runs`; task `max_active_tis_per_dag`; pool out of slots; no Celery worker listening on the task's queue; Kubernetes can't schedule pods (quota, resources); executor not running; tasks waiting on `depends_on_past`.

**20.** (a) LocalExecutor (or a small managed environment). (b) CeleryExecutor (fast start, worker fleet). (c) KubernetesExecutor or KubernetesPodOperator with per-task images and GPU node pools.

**21.** The revenue DAG's final task gets `outlets=[Asset("warehouse://gold/daily_revenue")]`; the dashboard DAG uses `schedule=[that asset]` (or `AssetOrTimeSchedule` if it must also run at 07:00). Remove the ExternalTaskSensor.

## F. Design
**22.** One possible design:
- Streaming Kafka → bronze runs continuously (Ch 14), not in Airflow. A small hourly DAG checks bronze freshness/lag and alerts.
- `silver_gold_daily` (CronDataIntervalTimetable daily 00:30 UTC): DatabricksRunNowOperator for silver then gold jobs with `run_date={{ ds }}`, deferrable; outlet asset `lake://gold/orders_daily`.
- `dbt_warehouse` scheduled on that asset: Cosmos DbtTaskGroup (`dbt build --vars run_date`); outlet `warehouse://marts/revenue`.
- `quality_checks` on the marts asset: tests + row-count reconciliation vs Postgres (CDC source); retries 0; failure → PagerDuty in business hours, Slack otherwise.
- `exec_dashboard_refresh` on `marts & quality_passed` assets.
- All tasks idempotent by `ds`, backfills via `airflow backfill create`, Deadline Alert "marts not done by 06:00 IST", pools for the warehouse, secrets from the cloud secrets manager, DAG integrity tests in CI.

---

**Next:** [17: Interview Questions](17-interview-questions.md)
