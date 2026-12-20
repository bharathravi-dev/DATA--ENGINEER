# 02: Spark Architecture: Driver, Executors, Cluster Manager ⭐

> Every Spark application has **one driver** (the brain that plans) and **many executors** (the workers that run tasks), started by a **cluster manager**. This is the first question in most Spark interviews. This lesson draws it, explains each part's job and failure modes, and then shows what the same picture looks like on your laptop.

## What you'll learn
- The three roles and how they talk to each other
- Cores, task slots and why "4 executors × 4 cores = 16 tasks at a time"
- What lives in the driver's memory vs the executors'
- What happens when an executor or the driver dies
- `local[4]` decoded, with real output from the lab

**Lab:** [project/labs/lab_02_architecture.py](project/labs/lab_02_architecture.py) · output in [results/labs/lab_02_architecture.txt](project/results/labs/lab_02_architecture.txt)

---

## 1. The picture

```
                          ┌──────────────────────────────────┐
                          │          CLUSTER MANAGER          │
                          │ (YARN / Kubernetes / Standalone / │
                          │  Databricks)  hands out machines  │
                          └───────────────┬──────────────────┘
                     1. "I need 3 executors, │ 2. starts executor
                        4 cores, 8 GB each"  │    processes
  ┌──────────────────────────────┐          │
  │           DRIVER             │◄─────────┘
  │  your main program           │
  │  SparkSession / SparkContext │        3. sends TASKS (code + which partition)
  │  builds the DAG, plans       │─────────────────────────────────────────────┐
  │  stages, schedules tasks,    │                                             │
  │  tracks results, serves UI   │◄────────── 4. task status, small results ───┤
  └──────────────────────────────┘                                             │
            ┌──────────────────────────┬──────────────────────────┬────────────┘
            ▼                          ▼                          ▼
  ┌──────────────────┐       ┌──────────────────┐       ┌──────────────────┐
  │ EXECUTOR 1 (JVM) │       │ EXECUTOR 2 (JVM) │       │ EXECUTOR 3 (JVM) │
  │ 4 cores = 4 slots│◄─────►│ 4 slots          │◄─────►│ 4 slots          │
  │ [t][t][t][t]     │shuffle│ [t][t][t][t]     │shuffle│ [t][t][t][t]     │
  │ cache, shuffle   │ data  │ cache, shuffle   │ data  │ cache, shuffle   │
  │ files            │       │ files            │       │ files            │
  └──────────────────┘       └──────────────────┘       └──────────────────┘
            reads/writes data directly from S3 / ADLS / GCS / HDFS
```

| Role | Does | Doesn't |
|---|---|---|
| **Driver** | Runs your `main`/notebook; turns code into a plan (DAG → stages → tasks); asks for resources; schedules tasks on executors; collects results of actions like `collect()`; hosts the Spark UI (port 4040) | Process the bulk of the data (unless you `collect()` it there) |
| **Executor** | A JVM process on a worker machine. Runs tasks in threads (one per core), keeps cached partitions, writes and serves shuffle files, reports back | Decide what to do next |
| **Cluster manager** | Allocates machines/containers for executors (and sometimes the driver) | Understand your job at all |
| **Task** | The smallest unit of work: "run this stage's code on partition 17" | — |

**Data never flows through the driver** in normal work. Executors read from storage, exchange shuffle data with each other, and write results back. The driver only gets small things: task status, and the result of actions like `count()` or `collect()`.

---

## 2. Cores, slots, parallelism

Each executor core runs **one task at a time**. So:

```
total task slots = number of executors × cores per executor
3 executors × 4 cores = 12 tasks running at once
```

A stage with 120 tasks (say, 120 file splits) runs in about 10 "waves" of 12. That's why the number of partitions matters so much (Ch 11): too few and cores sit idle; too many and you pay scheduling overhead per task.

Typical settings (`spark-submit` flags, lesson 07):

| Setting | Meaning | Common value |
|---|---|---|
| `--num-executors` / `spark.executor.instances` | How many executors (or let dynamic allocation decide) | depends on data |
| `--executor-cores` | Cores (slots) per executor | 4–5 |
| `--executor-memory` | JVM heap per executor | 8–16 GB |
| `--driver-memory` | Driver heap | 2–8 GB |

---

## 3. Failure: what happens when things die

| Failure | What Spark does |
|---|---|
| A **task** fails (bad record, network blip) | Retries it, up to `spark.task.maxFailures` (4) times, possibly on another executor |
| An **executor** dies (machine lost, spot instance taken, OOM) | Its running tasks are re-run elsewhere. Lost cached partitions and shuffle files are **recomputed from lineage** (lesson 08) |
| The **driver** dies | The whole application fails. All state (the plan, task tracking) was in the driver |

This is why the usual cloud setup is an **on-demand driver and spot workers** (Ch 6 lesson 03): losing a worker costs time, losing the driver costs the job.

---

## 4. On your laptop: `local[4]`

Real output from the lab:

```
== 1. Session and context ==
    spark.version          : 4.0.5
    master                 : local[4]   (local[4] = 4 worker threads in this one JVM)
    app name / id          : lab02 / local-1797308258291
    defaultParallelism     : 4
    spark.sql.shuffle.partitions: 8
    Spark UI               : http://192.0.2.2:4040

== 2. Executors (from the monitoring API) ==
    id=driver  cores=4  maxMemory=434 MB  activeTasks=0
```

In **local mode**, there's no cluster manager and no separate executors. One JVM plays driver **and** executor, with 4 threads as task slots. That's why the executor list has a single entry with id `driver` and 4 cores. The plan, stages, tasks and shuffles are exactly the same as on a cluster; only the "network" between executors is missing. `local[*]` uses one thread per CPU core.

`maxMemory=434 MB` is the memory available for execution and caching (a fraction of the default 1 GB driver heap, Ch 11 lesson on memory). Your number depends on `--driver-memory`.

---

## 5. Databricks and serverless

On a Databricks classic cluster, the "driver node" runs the driver and each "worker node" runs one executor (with all its cores). On **serverless**, Databricks manages executors for you and scales them; you don't see nodes, but the same driver/executor model runs underneath.

---

## Try it
1. Run the lab and open the Spark UI's **Executors** tab (add `input()` before `spark.stop()`). What do you see?
2. A cluster has 5 workers with 16 cores each, one executor per worker. A stage has 400 tasks of about 1 minute each. Roughly how long does the stage take?
3. Your job calls `df.collect()` on a 50 GB result and the driver crashes with OutOfMemoryError. Using the picture above, explain why, and give two alternatives.
4. Why is losing a spot worker survivable but losing the driver isn't?

Solutions: [14-solutions.md](14-solutions.md#02-architecture).

---

**Next:** [03: SparkSession vs SparkContext](03-sparksession-vs-sparkcontext.md)
