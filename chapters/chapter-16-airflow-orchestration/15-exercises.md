# 15: Exercises

> 22 exercises. Put your DAGs in `project/dags/` (the running Airflow picks them up within ~10 s) and drive them from the UI, the CLI (`airflow dags test <dag_id> <date>`) or the REST API (`project/common.py`). Solutions in [16-solutions.md](16-solutions.md).

## A. Basics (lessons 01–02)
1. Name the Airflow 3 components and what breaks if each one is down: scheduler, dag-processor, triggerer, api-server, metadata DB.
2. Write a DAG `ex02_etl` with `extract >> transform >> [load_pg, load_s3] >> notify` using EmptyOperators. Add `cleanup` that always runs and `alert` that runs only if a load failed.
3. What's wrong with this DAG file? `start_date=datetime.now()`, `requests.get(api)` at module level, `dag_id` reused from another file.
4. A branch returns `"weekday_report"`. The join task after both branches has the default trigger rule. What happens and why?

## B. Scheduling (lesson 03)
5. Write cron expressions: every 10 minutes; 07:15 Mon–Fri; 1st of each month at 01:00; every Sunday at midnight.
6. A DAG has `schedule="@daily"`, `start_date=2026-01-01`, `catchup=True`, and is unpaused on 2026-03-15. In Airflow 3, how many runs are created and what are their logical dates? What changes with CronDataIntervalTimetable?
7. A task must process "yesterday's" data. Write the templated date for (a) CronTriggerTimetable, (b) CronDataIntervalTimetable.
8. Why must `start_date` be static?

## C. XComs, Variables, Connections, sensors (lessons 04–05)
9. A task returns a 2 GB DataFrame. What happens, and what should it do instead?
10. Define a Postgres connection with an environment variable and read it in a task. Where should it live in production?
11. Your BashOperator `bash_command="scripts/run.sh"` fails with TemplateNotFound. Why, and two fixes?
12. 50 DAGs each have 5 sensors waiting up to 4 hours for S3 files, using poke mode. What goes wrong? Fix it two ways.

## D. TaskFlow, mapping, retries (lessons 06–08)
13. Rewrite a PythonOperator + `xcom_pull` pair with TaskFlow.
14. A task lists 3,000 files to process. Design the mapping so the scheduler isn't overloaded and at most 10 files process at once.
15. Which of these should have retries: (a) call a flaky REST API, (b) a schema validation check, (c) `INSERT INTO` without dedupe, (d) trigger a Databricks job by id?
16. Airflow 2 used `sla=timedelta(hours=2)`. What do you use in Airflow 3, and what else would you add to catch late data?

## E. Backfills, executors, assets (lessons 09–11)
17. Make this idempotent: `INSERT INTO gold.daily_revenue SELECT order_date, sum(amount) FROM silver.orders WHERE order_date = CURRENT_DATE - 1 GROUP BY 1`.
18. Write the CLI command to reprocess only failed runs between 2026-03-01 and 2026-03-31 with at most 4 runs at once.
19. Tasks sit in `queued` for minutes while workers look idle. List five possible causes.
20. Choose an executor for: (a) a 3-person team on one VM, (b) 5,000 short tasks/hour, (c) tasks needing different Python versions and GPUs.
21. Convert "dashboard DAG at 07:00 with an ExternalTaskSensor on revenue_dag" into asset scheduling.

## F. Design
22. Design the orchestration for FoodRun: hourly order ingestion (Kafka → bronze is streaming, Ch 14), daily silver/gold Databricks jobs, dbt models in the warehouse, a daily quality check, and an executive dashboard refresh. Which DAGs, schedules, assets, sensors, alerts?

---

**Next:** [16: Solutions](16-solutions.md)
