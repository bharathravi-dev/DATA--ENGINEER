# More Scenarios 02: The Airflow Scheduler Looks Stuck

> "Nothing has run since 02:00. The UI shows tasks queued but not running." Orchestrator incidents block every pipeline at once; a calm, ordered check list matters more than deep knowledge.

---

## 1. Symptoms and likely causes
| Symptom | Likely cause |
|---|---|
| DAG runs not created at all | Scheduler process down or unhealthy; DAG paused; DAG import error; `start_date`/schedule misconfigured |
| Tasks stay `scheduled` | No free slots: pool full, `max_active_tasks`/`max_active_runs` reached, global `parallelism` |
| Tasks stay `queued` | Executor or workers down (Celery workers, Kubernetes pods pending on resources/quotas) |
| Tasks `running` for hours | Hung external call without timeout; zombie tasks after worker loss |
| Everything slow | Metadata database overloaded (long queries, too many DAG files parsed too often) |

## 2. The answer
- **Clarify:** all DAGs or some? Since when? Any deploy, upgrade, or infrastructure change?
- **Contain:** tell data consumers; pause non-critical DAGs to free capacity once it recovers; stop backfills.
- **Diagnose, in order:**
  1. Scheduler health: the UI health endpoint, `airflow jobs check --job-type SchedulerJob`, scheduler logs.
  2. DAG import errors in the UI (one broken import can hide a DAG).
  3. Pools and concurrency limits: is a backfill holding every slot?
  4. Executor: workers alive? Kubernetes pods `Pending` (quota, node pool)?
  5. Metadata DB: CPU, connections, slow queries; disk.
- **Fix:** restart the scheduler if unhealthy; clear zombie/stuck tasks; give backfills their own pool; raise worker capacity; fix the import error.
- **Prevent:** alert when no task has succeeded for N minutes and on scheduler heartbeat; execution timeouts on every task; separate pools for backfills; DAG parsing time monitored; metadata DB maintenance (`airflow db clean`).

## 3. Follow-ups
- *"After recovery, 300 runs start at once."* `catchup=False` where history isn't needed; `max_active_runs`; pools to throttle.
- *"How do you make sure nothing was skipped?"* Compare expected vs successful runs per DAG for the outage window; run idempotent tasks for missing dates.
- *"Airflow 3 changes?"* Tasks talk to an API server instead of the DB directly, DAG versioning, and a separate DAG processor; check those components too (Ch 16).

## Check yourself
1. What is the difference between `scheduled` and `queued` stuck tasks?
2. Which alert would have caught this at 02:05?
3. How do you stop one backfill from starving daily DAGs?
