# 17: Interview Questions

> 25 questions in rough order of difficulty, then rapid-fire. Airflow questions almost always include idempotency/backfills and the scheduling dates.

## Basics
1. **Explain Airflow's architecture.** → [01](01-airflow-architecture.md)
2. **What changed in Airflow 3?** Task Execution API, api-server, assets, CronTriggerTimetable default, catchup False, SLAs removed, Task SDK imports. → [01](01-airflow-architecture.md)
3. **DAG vs task vs operator vs task instance vs DAG run?** → [02](02-dags-tasks-operators.md)
4. **What are trigger rules? Give examples.** one_failed for alerts, all_done for cleanup, none_failed_min_one_success after branches.
5. **Why shouldn't you put heavy code at the top level of a DAG file?** The dag-processor parses it continuously.

## Scheduling ⭐⭐
6. **What is the logical date (execution_date)?** → [03](03-scheduling-catchup.md)
7. **A daily DAG ran on the 2nd for the 1st. Why?** Data interval timetable: the run for a day starts when it ends.
8. **What does catchup do? What's the default now?** Creates missed runs on unpause; False in Airflow 3.
9. **Why must start_date be static?**
10. **How do you handle timezones?** Timezone-aware start_date; cron evaluated in that zone; UTC for pipelines.

## Data passing and config
11. **What are XComs and their limits?** → [04](04-xcom-variables-connections.md)
12. **How do you manage secrets?** Connections/Variables in a secrets backend; env vars; never in code.
13. **Poke vs reschedule vs deferrable?** → [05](05-sensors-deferrable.md)
14. **TaskFlow API benefits?** → [06](06-taskflow-api.md)
15. **What is dynamic task mapping? Limits?** → [07](07-dynamic-task-mapping.md)

## Reliability ⭐⭐
16. **What makes a task idempotent? Why does it matter?** → [09](09-backfills-idempotency.md)
17. **How do you backfill a month safely?**
18. **Retries: when yes, when no?** → [08](08-retries-slas-alerting.md)
19. **How do you alert on failures and late pipelines?** Callbacks/notifiers, Deadline Alerts, freshness checks.
20. **A task is stuck in queued. How do you debug?** Concurrency limits, pools, executor capacity, queues.

## Scale and architecture
21. **Compare Local, Celery and Kubernetes executors.** → [10](10-executors.md)
22. **What are assets and when would you use them over sensors?** → [11](11-assets-data-aware-scheduling.md)
23. **How do you trigger Databricks/EMR/Glue/dbt from Airflow?** → [12](12-triggering-external-jobs.md)
24. **MWAA vs Composer vs Astronomer?** → [13](13-managed-airflow.md)
25. **Walk me through a production DAG you built.** The mini project: sensor, mapping, idempotent loads, quality gate, assets, backfill and the bugs found. → [14](14-mini-project-foodrun-daily.md)

## Rapid-fire
| Q | A |
|---|---|
| Default trigger rule | all_success |
| Default executor (Airflow 3) | LocalExecutor |
| Where are XComs stored | Metadata DB (or object storage backend) |
| Env var for a Variable | `AIRFLOW_VAR_<NAME>` |
| Env var for a Connection | `AIRFLOW_CONN_<CONN_ID>` |
| Process that runs deferred tasks | Triggerer |
| Replacement for SubDAGs | TaskGroups |
| Airflow 3 name for datasets | Assets |
| CLI to test a DAG run locally | `airflow dags test <dag_id> <date>` |
| CLI backfill (Airflow 3) | `airflow backfill create --dag-id ... --from-date ... --to-date ...` |

---

**Next:** [18: Practice Plan and Checklist](18-practice-plan-and-checklist.md)
