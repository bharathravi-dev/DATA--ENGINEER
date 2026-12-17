# 04: Cloud Orchestration: Databricks Workflows, ADF, Step Functions & Glue, Composer

> A Spark job is one step. Production needs a **schedule, dependencies, retries, alerts, parameters and history**. Every cloud has a native orchestrator; Airflow (Chapter 16) is the cross-cloud one. This lesson shows the same FoodRun daily pipeline defined in four of them, and checks the definitions the way a CI pipeline would.

## What you'll learn
- What an orchestrator does (and what it shouldn't do)
- Databricks Workflows job JSON: tasks, dependencies, job clusters, retries, parameters
- Azure Data Factory triggering Databricks; AWS Step Functions running Glue and EMR; GCP Composer running Dataproc
- How to choose

**Files:** [project/orchestration/](project/orchestration/) · **Lab:** [project/labs/lab_04_orchestration_configs.py](project/labs/lab_04_orchestration_configs.py) parses and checks them · output in [results/labs/lab_04_orchestration_configs.txt](project/results/labs/lab_04_orchestration_configs.txt). ⚠️ NOT RUN on the real services (they need cloud accounts); field names follow the public docs as of 2026, ⚠️ VERIFY against current docs before using.

---

## 1. What an orchestrator is for
| Does | Doesn't |
|---|---|
| Schedule (cron, event, file arrival) | Move or transform big data itself (that's Spark/the warehouse) |
| Run tasks in dependency order, in parallel where possible | Hold business logic |
| Pass parameters (run date) to tasks | Replace idempotent jobs: retries only work if a re-run is safe |
| Retry, time out, alert, keep run history | |
| Backfill past dates | |

The FoodRun pipeline used in every example:
```
ingest_ratings_api ──┐
                     ├──► build_gold ──► quality_checks
ingest_orders_jdbc ──┘
```

## 2. Databricks Workflows (Lakeflow Jobs)
[databricks_job.json](project/orchestration/databricks_job.json) is a Jobs API 2.1 definition. The lab reads it:
```
schedule: 0 30 1 * * ? (Asia/Kolkata), max_concurrent_runs=1
tasks: 4, missing dependencies: none
run order: ingest_ratings_api -> ingest_orders_jdbc -> build_gold -> quality_checks
run in parallel at the start: ['ingest_ratings_api', 'ingest_orders_jdbc']
job cluster: autoscale {'min_workers': 2, 'max_workers': 8}, engine PHOTON, SPOT_WITH_FALLBACK
```
What to notice:
- **Quartz cron** with seconds first (`0 30 1 * * ?` = 01:30 daily) and an explicit **timezone**.
- `max_concurrent_runs: 1` so a slow run and the next scheduled run don't write at the same time.
- A **job cluster** shared by all tasks: created at the start, deleted at the end. Spot with fallback, first node on-demand (the driver).
- **Task types**: `python_wheel_task` (packaged code, lesson 03), `notebook_task`, `spark_python_task`, `sql_task`. Others exist: dbt, pipeline (DLT), "run job".
- **Parameters** with dynamic values (`{{job.start_time.iso_date}}`) passed to every task, so a re-run or backfill of a given date is reproducible.
- Per-task **retries** with a wait, a job **timeout**, failure **notifications**.
- In practice you keep this in Git and deploy it with **Databricks Asset Bundles** (`databricks.yml`) or Terraform rather than clicking in the UI (Ch 19). Databricks has been renaming Workflows to "Lakeflow Jobs" ⚠️ VERIFY current naming.

## 3. Azure Data Factory triggering Databricks
[adf_pipeline.json](project/orchestration/adf_pipeline.json):
```
Copy               Copy orders from SQL Server      after: start
DatabricksNotebook Run Databricks transform         after: Copy orders from SQL Server [Succeeded]
WebActivity        Alert on failure                 after: Run Databricks transform [Failed]
```
- ADF is strong at **copying** from many sources (its Copy activity has 90+ connectors and a self-hosted integration runtime for on-prem databases) and at calling compute (Databricks, Synapse, Fabric notebooks).
- Dependencies have **conditions** (`Succeeded`, `Failed`, `Completed`, `Skipped`): the failure path is part of the graph.
- `@pipeline().parameters.run_date` is ADF's expression language; triggers (schedule, **tumbling window** for backfills, storage events) pass the date.
- The Databricks linked service usually points at a **job cluster** configuration; authentication via managed identity.
- A very common Azure pattern: **ADF for ingestion and scheduling, Databricks for transformation**. Microsoft Fabric's Data Factory is the successor experience ⚠️ VERIFY.

## 4. AWS Step Functions with Glue and EMR
[step_functions.asl.json](project/orchestration/step_functions.asl.json) in Amazon States Language:
```
IngestWithGlue   glue:startJobRun.sync            retries=2 on error -> NotifyFailure
TransformOnEMR   elasticmapreduce:addStep.sync    retries=1 on error -> NotifyFailure
NotifyFailure    sns:publish                      retries=0 on error -> -
```
- `.sync` integrations make Step Functions **wait** for the Glue job / EMR step to finish and fail if it fails.
- `Retry` (with backoff) and `Catch` (route to an alert) are declared per state.
- Scheduling comes from **EventBridge Scheduler** rules that start the state machine.
- [glue_job.py](project/orchestration/glue_job.py) shows a Glue job with **job bookmarks** (`transformation_ctx` + `job.commit()`): Glue's built-in incremental state, the managed version of lesson 07's watermark.
- AWS also offers **MWAA** (managed Airflow) when teams prefer DAGs in Python.

## 5. GCP Cloud Composer (managed Airflow) with Dataproc
[composer_dag.py](project/orchestration/composer_dag.py): create cluster → submit PySpark → delete cluster with `trigger_rule=ALL_DONE`, so the cluster is deleted even when the job fails. That one line is a cost-saving interview point. Dataproc Serverless batches avoid cluster management entirely. Airflow itself is Chapter 16.

## 6. Choosing
| Situation | Good fit |
|---|---|
| Everything runs on Databricks | Databricks Workflows (cheapest to operate, lineage, repair-run of failed tasks) |
| Azure, many sources including on-prem SQL Server | ADF (or Fabric pipelines) for copy + Databricks for transforms |
| AWS serverless, event-driven, many AWS services | Step Functions + EventBridge; Glue for simple ETL |
| Many tools across clouds, complex dependencies, Python-defined DAGs | Airflow (MWAA, Composer, Astronomer, self-hosted) |

Whatever you choose: definitions in Git, deployed by CI (Ch 19), parameters for dates, idempotent tasks, alerts that reach a human, and no business logic inside the orchestrator.

## Try it
1. Add a task `notify_finance` to the Databricks job that depends on `quality_checks`, and rerun the lab. Then make it depend on a task that doesn't exist: does the lab catch it?
2. Add an ADF `If Condition` that skips the transform when the copy read 0 rows. Which output property of the Copy activity would you test? ⚠️ look it up.
3. In the ASL file, add a `Choice` state that skips EMR on Sundays.

## Key takeaways
- Orchestrators schedule, order, parameterise, retry and alert; Spark does the data work.
- Each cloud's native option: Databricks Workflows, ADF, Step Functions (+ Glue/EMR), Composer (Airflow).
- Keep definitions in code, validate them in CI, and make every task safe to re-run.

Next: [05: Reading REST APIs](05-reading-rest-apis.md)
