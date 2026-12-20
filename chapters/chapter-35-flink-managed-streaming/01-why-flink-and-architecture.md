# 01: Why Flink, and How It Runs

> Apache Flink is a distributed engine for **stateful computations over streams**. It processes each event as it arrives (no micro-batches), keeps large keyed state reliably, works in **event time**, and gives exactly-once results through checkpoints. Ch 14 used Spark Structured Streaming; this chapter is the engine most real-time platforms (Uber, Netflix, Alibaba, Swiggy-style delivery apps, banks' fraud teams) standardise on.

---

## 1. Where Flink fits
| Need | Typical choice |
|---|---|
| Per-event latency in milliseconds, complex state (fraud, ETAs, live ops) | **Flink** |
| Streaming ETL into a lakehouse at seconds-to-minutes latency, team already on Spark | Spark Structured Streaming (Ch 14), or Spark's real-time mode |
| Logic inside a Kafka-based microservice, no cluster to run | Kafka Streams |
| SQL views kept up to date for apps and dashboards | A streaming database (RisingWave, Materialize) or Flink SQL |
| Managed, serverless, GCP-native | Dataflow (Beam, Ch 33) |

Flink's strengths: true event-at-a-time processing, event time and watermarks as first-class concepts, **large state** (terabytes in RocksDB or remote ForSt state), **savepoints** for upgrades, and one engine for streaming and batch with the same SQL.

## 2. The runtime
```
                 ┌──────────── JobManager ────────────┐
 client ──job──► │ Dispatcher · ResourceManager ·     │ ── checkpoints ──► durable storage (S3, HDFS, local here)
 (SQL client,    │ JobMaster (one per job): schedules │
  REST, PyFlink) │ tasks, coordinates checkpoints     │
                 └───────────────┬────────────────────┘
                                 │ deploys tasks into slots
        ┌────────────────────────┴───────────────────────┐
   TaskManager 1 (2 slots)                         TaskManager 2 (2 slots)
   [Source→Filter→Map] [Reduce→Sink]               [Source→Filter→Map] [Reduce→Sink]
```
| Term | Meaning |
|---|---|
| **JobManager** | Coordinator: turns the job into an execution graph, schedules tasks, triggers checkpoints, handles failures |
| **TaskManager** | Worker JVM that runs tasks; offers **task slots** (a fixed share of its memory) |
| **Parallelism** | How many parallel instances (subtasks) an operator runs; set per job or per operator |
| **Operator chaining** | Consecutive operators with a FORWARD connection run in one thread (one task): no serialization between them |
| **Slot sharing** | One slot can hold one subtask of every operator in the job, so a job needs as many slots as its highest parallelism |
| **Key groups** | `keyBy` hashes keys into key groups (count = max parallelism); each subtask owns a range. Rescaling moves key groups, not individual keys |

Lab 05's crash shows slot sharing in practice: with parallelism 2 and 2 slots per TaskManager, all of the job's tasks sat on **one** TaskManager, so killing the other one did nothing. The lab looks up which TaskManager actually runs the tasks before killing it.

## 3. Deployment modes
| Mode | What it is | Use |
|---|---|---|
| **Application mode** | One cluster per application; `main()` runs on the JobManager | Production default (Kubernetes operator, managed services) |
| **Session mode** | Long-running cluster that many jobs share | Dev, SQL gateways, many small jobs (labs 05 here) |
| Local / mini-cluster | Everything in one JVM | Tests, PyFlink labs 02–04, 06–07 here |

Per-job mode was removed in Flink 2.0. On Kubernetes the **Flink Kubernetes Operator** manages `FlinkDeployment` resources: upgrades with savepoints, HA, and the autoscaler (lesson 08).

## 4. APIs, from low to high level
| API | For |
|---|---|
| **DataStream API** (Java, Python) | Full control: state, timers, custom windows, side outputs (lessons 02–04) |
| **Table API / Flink SQL** | Declarative pipelines: windows, joins, dedup, CDC, lakehouse sinks (lessons 06–07). Most new pipelines start here |
| Process table functions (PTFs) | SQL-callable functions with state and timers (2.1+), bridging the two |

## 5. Flink 2.x in one paragraph
Flink 2.0 (2025) removed the DataSet API, the Scala API and the legacy `SourceFunction`/`SinkFunction`, made Java 17 the default, and added **disaggregated state** (the ForSt backend keeps state in object storage with a local cache, so recovery and rescaling don't download everything). 2.1 and 2.2 added AI functions in SQL (`ML_PREDICT`, `VECTOR_SEARCH`), the VARIANT type for semi-structured data, delta joins and process table functions. This chapter uses **Flink 2.2.2** (PyFlink 2.2.2 and the `flink:2.2.2-java21` image); Amazon Managed Service for Apache Flink added the 2.2 runtime in March 2026.

## Check yourself
1. A job has parallelism 4 everywhere. How many slots does it need with slot sharing on?
2. Why does chaining matter for performance?
3. Application mode or session mode for a production fraud job, and why?

---

**Next:** [02: The DataStream API](02-datastream-api.md)
