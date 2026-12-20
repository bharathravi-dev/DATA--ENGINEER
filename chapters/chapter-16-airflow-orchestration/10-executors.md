# 10: Executors: Local, Celery, Kubernetes (and Concurrency Controls)

> The executor decides where task code runs. It's the main architecture decision when you deploy Airflow, and it explains most "why are my tasks queued?" questions together with parallelism, max_active_tasks and pools.

## What you'll learn
- LocalExecutor, CeleryExecutor, KubernetesExecutor, EdgeExecutor, and hybrid executors
- Concurrency knobs: `parallelism`, `max_active_tasks`, `max_active_runs`, `max_active_tis_per_dag`, pools
- Picking an executor

**DAG:** [project/dags/l10_executor_parallelism.py](project/dags/l10_executor_parallelism.py) · **Lab:** [project/labs/lab_10_executor_parallelism.py](project/labs/lab_10_executor_parallelism.py) · output [results/labs/lab_10_executor_parallelism.txt](project/results/labs/lab_10_executor_parallelism.txt)

---

## 1. Lab: six 3-second tasks on LocalExecutor
```
6 tasks, defaults (parallelism 32, max_active_tasks 16)    -> run took   3.4 s
6 tasks, max_active_tasks=2                                -> run took  11.1 s
4 tasks in pool warehouse_pool (1 slot)                    -> run took  13.4 s
```

## 2. Executors
| Executor | Where tasks run | Pros | Cons |
|---|---|---|---|
| **LocalExecutor** | Subprocesses on the scheduler machine | Simple, no extra infra | Limited to one machine |
| **CeleryExecutor** | Long-running worker fleet fed by a broker (Redis/RabbitMQ) | Low task start latency, scale workers horizontally, queues per worker type | Broker + workers to run; shared dependencies on workers |
| **KubernetesExecutor** | A new pod per task | Isolation, per-task resources/images, scale to zero | Pod start latency (seconds), needs Kubernetes |
| **EdgeExecutor** (Airflow 3, provider) | Remote workers that pull work over HTTP (Task Execution API) | Run tasks in other networks/regions/on-prem | Newer |
| Multiple executors | `executor = CeleryExecutor,KubernetesExecutor`, per task `executor="KubernetesExecutor"` | Fast small tasks + isolated heavy ones | More config |

(SequentialExecutor, the old SQLite default, is gone in Airflow 3 ⚠️ VERIFY; standalone uses LocalExecutor even on SQLite, as here.)

## 3. Concurrency knobs
| Setting | Scope | Default |
|---|---|---|
| `[core] parallelism` | Running TIs per scheduler | 32 |
| `max_active_tasks` (DAG) | Running TIs of one DAG (all its runs) | 16 |
| `max_active_runs` (DAG) | Concurrent runs of one DAG | 16 |
| `max_active_tis_per_dag` (task) | Running instances of one task across runs | none |
| **Pools** (`pool="warehouse_pool"`, slots) | Any tasks sharing a resource, across DAGs | `default_pool` 128 |
| Celery `worker_concurrency`, queues | Per worker | 16 |

Tasks stuck in `queued`/`scheduled` usually hit one of these, or the executor has no capacity (Kubernetes quota, no Celery worker for that queue).

## 4. Choosing
- Learning, small teams, < a few hundred tasks/hour: LocalExecutor (or a managed service).
- Many short tasks, steady load: Celery.
- Mixed dependencies, heavy tasks, Kubernetes already in place: KubernetesExecutor, or Celery + KubernetesPodOperator for heavy steps.
- Either way, heavy compute belongs in Spark/Databricks/warehouses; Airflow tasks should mostly **trigger and wait** (deferrable).

## 5. Interview answer
> "LocalExecutor runs tasks as subprocesses on one machine; Celery runs them on a scalable worker fleet through a broker; Kubernetes starts a pod per task for isolation and per-task resources at the cost of startup latency. Throughput is also bounded by parallelism, max_active_tasks, max_active_runs and pools, which I use to protect shared systems like a warehouse."

---

**Next:** [11: Assets (Datasets): Data-aware Scheduling](11-assets-data-aware-scheduling.md)
