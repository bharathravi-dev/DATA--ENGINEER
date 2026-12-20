# 01: Why Spark?

> Spark is a **distributed processing engine**: you write one program, and it runs on one laptop or on a thousand machines, splitting the data into pieces and processing them in parallel. This short lesson says what problem it solves, what it replaced, and where you'll meet it.

## What you'll learn
- The problem: data too big or too slow for one machine
- What Spark improved over MapReduce (Ch 5)
- Spark's pieces: Core, SQL/DataFrames, Structured Streaming, MLlib
- Where Spark runs in 2026: Databricks, EMR, Dataproc, Synapse/Fabric, Kubernetes

---

## 1. The problem

A single Python script with pandas is great up to a few GB. Beyond that you hit limits: memory (the data doesn't fit), time (one CPU core does the work) and reliability (if the machine dies, start again). Chapter 5 showed the answer: **scale out** across many machines (lesson 02 there). Spark is the most used engine for doing that.

```
          one machine                                   Spark cluster
   ┌─────────────────────┐            ┌──────────┐  ┌──────────┐  ┌──────────┐
   │  1 TB of orders     │            │ 100 GB   │  │ 100 GB   │  │ 100 GB   │  ... ×10
   │  1 process, 1 core  │    ──►     │ 8 cores  │  │ 8 cores  │  │ 8 cores  │
   │  ~hours, or OOM     │            └──────────┘  └──────────┘  └──────────┘
   └─────────────────────┘                    each works on its own slice, in parallel
```

## 2. Spark vs MapReduce

| | Hadoop MapReduce (Ch 5) | Spark |
|---|---|---|
| Between steps | Writes every intermediate result to HDFS | Keeps data in memory when it can; spills to disk when it must |
| Programming model | One map + one reduce per job; chains of jobs | Any chain of operations in one application (a DAG) |
| APIs | Java mappers and reducers | Python, Scala, Java, R, **SQL**; DataFrames |
| Optimizer | None | **Catalyst** rewrites your query (lesson 06) |
| Workloads | Batch only | Batch, SQL, streaming, ML in one engine |
| Typical speed-up | — | 10–100× for multi-step jobs (mainly from avoiding disk between steps) |

Chapter 5 lesson 08 covered why Spark won. The short version: memory-first, a general DAG, and a SQL engine.

## 3. The pieces

```
┌────────────────────────────────────────────────────────────────────┐
│  Spark SQL / DataFrames   Structured Streaming   MLlib   (pandas API)│
├────────────────────────────────────────────────────────────────────┤
│  Catalyst optimizer  +  Tungsten execution engine                   │
├────────────────────────────────────────────────────────────────────┤
│  Spark Core: RDDs, scheduler (jobs/stages/tasks), shuffle, memory    │
├────────────────────────────────────────────────────────────────────┤
│  Cluster manager: Standalone · YARN · Kubernetes · Databricks       │
└────────────────────────────────────────────────────────────────────┘
        reads/writes: S3, ADLS, GCS, HDFS, Delta, Iceberg, Kafka, JDBC ...
```

You'll write DataFrame and SQL code almost all the time (Ch 9). This chapter teaches the layers underneath because that's where performance and interview questions live.

**Spark Connect** (Spark 3.4+, central in Spark 4): a thin client talks to a remote Spark server over gRPC. Databricks serverless and Databricks Connect use it. The DataFrame API is the same; the RDD API and `SparkContext` are **not** available through Spark Connect. That's one more reason to use DataFrames (lesson 11).

## 4. Where Spark runs

| Platform | Notes |
|---|---|
| **Databricks** | Managed Spark plus Photon, Delta, Unity Catalog (Ch 6). Most common in job postings in India |
| **AWS EMR / EMR Serverless, AWS Glue** | Spark on AWS; Glue is serverless Spark with a catalog (Ch 12, 18) |
| **GCP Dataproc / Dataproc Serverless** | Spark on Google Cloud |
| **Azure Synapse Spark pools, Microsoft Fabric** | Spark on Azure besides Azure Databricks |
| **Kubernetes** | Spark's own K8s scheduler, or the Spark operator |
| **Your laptop** | `pip install pyspark` + Java: `local[*]` mode, used for all labs here |

## Try it
1. `pip install pyspark`, then in Python: `from pyspark.sql import SparkSession; spark = SparkSession.builder.master("local[*]").getOrCreate(); spark.range(10).show()`. What number appears in `spark.sparkContext.defaultParallelism`, and how does it relate to your CPU?
2. Name two jobs you'd still do in pandas instead of Spark, and why.

Solutions: [14-solutions.md](14-solutions.md#01-why-spark).

---

**Next:** [02: Spark Architecture: Driver, Executors, Cluster Manager](02-architecture-driver-executors-cluster-manager.md)
