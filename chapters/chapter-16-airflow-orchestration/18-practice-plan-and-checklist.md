# 18: Practice Plan and Checklist

## 6-day plan (about 2 hours a day)
| Day | Do | Done when |
|---|---|---|
| 1 | Install, `./start_airflow.sh`, lessons 01–02, labs 01–02, exercises 1–4; click through the UI (grid, graph, logs) | You can explain each component and trigger rule |
| 2 | Lesson 03, lab 03, exercises 5–8 | You can explain logical date and data interval for both timetables without notes |
| 3 | Lessons 04–06, labs 04–06, exercises 9–13 | You can pass data, config and secrets correctly and pick a sensor mode |
| 4 | Lessons 07–09, labs 07–09, exercises 14–18 | You can make any task idempotent and run a backfill |
| 5 | Lessons 10–13, labs 10–11, exercises 19–22 | You can choose an executor and replace sensors with assets |
| 6 | Lesson 14: `./run_local.sh`, two "make it yours" items, interview questions | You can tell the mini project story, including the bugs |

## Roadmap checklist (Chapter 16)
### 16.1 Airflow basics
- [ ] Architecture: scheduler, webserver, executor, metadata DB, workers → [01](01-airflow-architecture.md)
- [ ] DAGs, tasks, operators → [02](02-dags-tasks-operators.md)
- [ ] Task dependencies (`>>`, `<<`) → [02](02-dags-tasks-operators.md)
- [ ] Scheduling, `start_date`, `catchup`, cron expressions → [03](03-scheduling-catchup.md)

### 16.2 Airflow advanced
- [ ] XComs, Variables, Connections → [04](04-xcom-variables-connections.md)
- [ ] Sensors (and deferrable operators) → [05](05-sensors-deferrable.md)
- [ ] TaskFlow API (`@task`, `@dag`) → [06](06-taskflow-api.md)
- [ ] Dynamic task mapping → [07](07-dynamic-task-mapping.md)
- [ ] Retries, SLAs, alerting (email / Slack) → [08](08-retries-slas-alerting.md)
- [ ] Backfills and idempotent tasks → [09](09-backfills-idempotency.md)
- [ ] Executors: Local, Celery, Kubernetes → [10](10-executors.md)
- [ ] Datasets / asset-based scheduling → [11](11-assets-data-aware-scheduling.md)
- [ ] Triggering Databricks, EMR, Glue and dbt from Airflow → [12](12-triggering-external-jobs.md)
- [ ] Managed Airflow: AWS MWAA, GCP Composer, Astronomer → [13](13-managed-airflow.md)

## Self-check
- [ ] I can say which day of data a run processes for any schedule and timetable.
- [ ] Every task I write is idempotent for its logical date.
- [ ] I know why a task is queued and which knob to turn.

When finished: `project/stop_airflow.sh` (`--clean` to delete the local Airflow DB and data).

Next chapter: [Chapter 17: Modern Data Stack, dbt & Cloud Warehouses](../chapter-17-dbt-cloud-warehouses/README.md)
