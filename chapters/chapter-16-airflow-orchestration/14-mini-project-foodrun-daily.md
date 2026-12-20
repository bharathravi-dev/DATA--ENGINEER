# 14: Mini Project: Operating the FoodRun Daily Pipeline ⭐⭐

> Build a production-shaped DAG and then do what on-call data engineers do: backfill history, handle a bad upstream file, re-run only what failed, wait for late data without wasting workers, and prove a re-run changes nothing. Verified against a ground truth at the end.

**DAGs:** [project/dags/foodrun_daily_orders.py](project/dags/foodrun_daily_orders.py) · **Driver:** [project/mini_project.py](project/mini_project.py) · output [project/results/mini_project.txt](project/results/mini_project.txt) · tests [project/tests/test_dags.py](project/tests/test_dags.py)

## 1. The pipeline
```
wait_for_landing (FileSensor, deferrable, timeout 6 h)          landing/<ds>/_SUCCESS
   -> list_city_files                                            landing/<ds>/orders_*.csv
      -> load_city.expand(path)   (mapped per city: validate, DELETE+INSERT the (day, city) partition in DuckDB)
         -> check_row_counts      (quality gate, retries=0: city with 0 rows, >20% rejected, or table != loaded)
            -> build_daily_revenue (outlet Asset foodrun://warehouse/daily_city_revenue)
foodrun_daily_report  (schedule=[REVENUE]) writes a report after every revenue update
```
Schedule `CronDataIntervalTimetable("0 0 * * *")`: the run for day D starts after D ends and `ds = D`. `catchup=False`: history comes from explicit backfills. Defaults: retries 2 with exponential backoff, failure callback = alert.

## 2. Run it
```bash
cd project && source .venv/bin/activate
./run_local.sh           # 8 DAG/unit tests, starts Airflow, runs mini_project.py -> results/mini_project.txt
```
Open http://localhost:8080 while it runs to watch the grid view.

## 3. What happened (2026-12-15)
```
== 1. backfill 03-01..03-06 (03-04 has a corrupted Mumbai file) ==
    run states: {03-01: success, 03-02: success, 03-03: success, 03-04: failed, 03-05: success, 03-06: success, 2026-12-14: running}
    failed run tasks: wait_for_landing success, list_city_files success, load_city[0..2] success,
                      check_row_counts failed, build_daily_revenue upstream_failed
    ALERT check_row_counts failed for 2026-03-04 (try 1): quality gate: {'city': 'Mumbai', 'loaded': 136, 'rejected': ...
== 2. fix the file upstream, re-run only failed days (reprocess_behavior=failed) ==
    run states: all six days success
== 3. trigger 03-07 before its files exist ==
    after 15 s: wait_for_landing deferred, everything downstream waiting
    files landed -> success
== 4. re-run 03-02 (already loaded) ==
    orders table before (4103, 3149986.78), after (4103, 3149986.78): unchanged = True
== 5. checks ==
    daily_city_revenue rows 21, expected 21, all equal: True
    total revenue 3,149,986.78 = truth 3,149,986.78
    report DAG runs (asset-triggered): 8, states ['success']
```
Reading it:
- The **2026-12-14 run** appeared when the DAG was unpaused: with `catchup=False` Airflow runs the latest finished interval. Its files never arrive in this lab, so its deferrable sensor waits in the triggerer without using a worker; the driver marks it failed at the end. In production that run would load yesterday.
- **The quality gate did its job**: loads for 03-04 completed, but the gate stopped `build_daily_revenue`, so the dashboard never showed bad numbers. No retries were wasted (`retries=0`).
- **Re-running only failed days** after the fix used `reprocess_behavior=failed`.
- **Idempotency**: clearing 03-02 re-ran every task; the table didn't change.
- **Asset scheduling**: the report ran after each revenue rebuild, with no sensor between the DAGs.

## 4. Bugs the first runs found (kept here because they're common)
1. `wait_for_landing >> load_city` only: `list_city_files` wasn't downstream of the sensor, so it ran immediately and failed with "no city files". Fix: `wait >> files`. The DAG test `test_mini_project_structure` now checks it.
2. Retries on the quality gate retried bad data 3 times. Fix: `@task(retries=0)`.
3. With the Airflow 3 default cron timetable the automatic run's logical date was today's date, so it looked for today's files. Fix: CronDataIntervalTimetable, so `ds` is the finished day (lesson 03).

## 5. Make it yours
1. Add a `Param` (`params={"min_amount": Param(50, type="number", minimum=0)}`) and use it instead of the Variable; trigger with `conf` from the UI.
2. Add a Slack notifier (or a webhook to a local `python -m http.server`) as the failure callback.
3. Add a Deadline Alert: run not finished 3 hours after its logical date + 1 day.
4. Replace DuckDB with a Postgres connection (`AIRFLOW_CONN_...`) and `SQLExecuteQueryOperator`.
5. Make `build_daily_revenue` emit asset metadata (row count) and show it in the report.
6. Run Airflow with Postgres + CeleryExecutor via the official docker-compose and compare.

---

**Next:** [15: Exercises](15-exercises.md)
