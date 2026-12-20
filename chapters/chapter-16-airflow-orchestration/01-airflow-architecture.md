# 01: Airflow Architecture ⭐

> Airflow is the most common orchestrator in data engineering job descriptions. It doesn't move data itself: it decides **when** each task runs, in **what order**, **retries** failures and keeps a **history** of every run. This lesson starts a real Airflow 3 on your laptop and looks at its parts.

## What you'll learn
- The components: scheduler, dag-processor, triggerer, api-server (UI + Task Execution API), executor, workers, metadata DB
- What changed in Airflow 3 (2025) and why you'll still see Airflow 2 at work
- Starting the local environment used by every lab in this chapter

**Lab:** [project/labs/lab_01_architecture.py](project/labs/lab_01_architecture.py) · output [results/labs/lab_01_architecture.txt](project/results/labs/lab_01_architecture.txt)

---

## 1. The pieces
```
            DAG files (Python)                                    ┌──────────────┐
  dags/ ───────────────> dag-processor ──serialized DAGs──>       │  metadata DB │  Postgres/MySQL
                                                                  │ (runs, task  │  (SQLite only locally)
  scheduler ── decides what runs now, creates DAG runs/TIs ─────> │  states,     │
     │                                                            │  XComs ...)  │
     └──> executor ──> workers run tasks ──Task Execution API──>  api-server ──> └──────────────┘
                         (Local: subprocesses; Celery: worker fleet; Kubernetes: one pod per task)
  triggerer ── runs deferred waits (async) for sensors/operators with deferrable=True
  api-server ── REST API + web UI (React in Airflow 3)
```
| Component | Job |
|---|---|
| **dag-processor** | Parses DAG files, stores serialized DAGs in the DB (a separate process in Airflow 3) |
| **scheduler** | Creates DAG runs on schedule, decides which task instances are ready, hands them to the executor |
| **executor** | *How* tasks run: Local (subprocesses), Celery (worker fleet), Kubernetes (pod per task), Edge (remote workers, Airflow 3) |
| **workers** | Run task code. In Airflow 3 they talk to the **Task Execution API**, not directly to the DB |
| **triggerer** | Runs async "wait" code for deferred tasks (lesson 05) |
| **api-server** | UI and REST API (`/api/v2`) |
| **metadata DB** | All state: DAG runs, task instances, XComs, connections, variables |

## 2. Lab output
```
metadatabase     healthy
scheduler        healthy
triggerer        healthy
dag_processor    healthy
[core] executor = LocalExecutor
[core] parallelism = 32                  # max task instances running at once, per scheduler
[core] max_active_tasks_per_dag = 16
[core] max_active_runs_per_dag = 16
[scheduler] catchup_by_default = False   # changed in Airflow 3 (was True)
19 DAGs, import errors: 0, paused at creation: 19 of 19
Airflow 3.4.1
```

## 3. Airflow 2 vs 3 (what interviewers may ask)
| Airflow 2 | Airflow 3 |
|---|---|
| Workers talk to the metadata DB | Workers use the **Task Execution API**: isolation, remote/edge workers, other languages later |
| Webserver (Flask) | **api-server** (FastAPI) + new React UI |
| Datasets | **Assets** (lesson 11) |
| `execution_date` | `logical_date` (can be empty for manual runs) |
| `schedule="@daily"` → data interval [yesterday, today) | Cron schedules use **CronTriggerTimetable**: logical date = run time (lesson 03) |
| `catchup=True` default | `catchup=False` default |
| SLAs (`sla=`) | Removed; **Deadline Alerts** (3.1+) |
| SubDAGs | Removed: use TaskGroups |
| `from airflow.decorators import dag, task` | `from airflow.sdk import dag, task` (Task SDK) |
| DAG versioning: none | DAG versions tracked; runs keep the version they started with |

Many companies still run Airflow 2.x (MWAA and Composer support both): know the differences, learn on 3.

## 4. Run it locally
```bash
cd project
python3 -m venv .venv && source .venv/bin/activate
pip install "apache-airflow==3.4.1" --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.13.txt
pip install -r requirements.txt
./start_airflow.sh            # airflow standalone in the background; UI http://localhost:8080 (no login: local only)
./stop_airflow.sh             # --clean wipes the DB and data
```
`airflow_env.sh` sets `AIRFLOW_HOME=project/work/airflow`, the DAGs folder to `project/dags`, and the Variables/Connections used in lesson 04. Always install Airflow **with the constraints file**: it pins ~200 dependencies to tested versions.

## 5. Interview answer
> "Airflow has a dag-processor that parses DAG files into the metadata database, a scheduler that creates runs and queues ready tasks, an executor that decides where tasks run (local processes, Celery workers or Kubernetes pods), a triggerer for deferred async waits, and an API server for the UI and REST API. In Airflow 3 workers report through the Task Execution API instead of touching the database directly."

---

**Next:** [02: DAGs, Tasks, Operators, Dependencies and Trigger Rules](02-dags-tasks-operators.md)
