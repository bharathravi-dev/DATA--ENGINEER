# Chapter 14: Spark Structured Streaming & CDC

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-14-spark-structured-streaming--cdc) (Phase 3, covered in the course 🎓 plus deep-dive topics ➕).
> Previous: [Chapter 13: Kafka & Event Streaming](../chapter-13-kafka-event-streaming/README.md) · Next: [Chapter 15: NoSQL (Cassandra)](../chapter-15-nosql-cassandra/README.md)
>
> **Before you start:** Finish Ch 13 (the labs use its Kafka cluster) and Ch 7 (Delta MERGE). Needs Python, PySpark and Java 17+.

## Why this chapter matters
- **Real-time is now a default requirement.** Live order dashboards, fraud checks and fresh lakehouse tables all run on streaming.
- **Watermarks, checkpoints and exactly-once are interview staples.** Every streaming round asks how you avoid losing or double counting data.
- **CDC is how operational databases reach the lake.** Almost every company syncs Postgres/MySQL tables into Delta with Debezium-style change streams.

## How this chapter is organised
Labs run Spark 4.0 Structured Streaming with Delta 4.0 against the **real 3-node Kafka cluster from Chapter 13**. CDC uses a SQLite database whose triggers write a change log (standing in for the Postgres WAL) and a Debezium-format publisher, so the whole CDC path runs on a laptop. Labs ran on 2026-12-15; outputs in [project/results/](project/results/). Lab numbers match lessons.

| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-micro-batch-model.md](01-micro-batch-model.md) ⭐ | Unbounded table, micro-batches, `readStream`/`writeStream`, progress metrics | lab 01 | 45 min |
| [02-sources-and-sinks.md](02-sources-and-sinks.md) ⭐ | Kafka source, files, Auto Loader, Delta/Kafka sinks, bronze → silver | lab 02 | 1 hr |
| [03-output-modes.md](03-output-modes.md) | Append, update, complete | lab 03 | 30 min |
| [04-triggers.md](04-triggers.md) | Default, processingTime, availableNow, once | lab 04 | 30 min |
| [05-checkpointing-fault-tolerance.md](05-checkpointing-fault-tolerance.md) ⭐⭐ | Write-ahead offsets, crash and recovery, idempotent writes | lab 05 | 1 hr |
| [06-watermarks-late-data.md](06-watermarks-late-data.md) ⭐⭐ | Event time, watermarks, late events, dedup | lab 06 | 1 hr |
| [07-windowed-aggregations.md](07-windowed-aggregations.md) | Tumbling, sliding, session windows | lab 07 | 45 min |
| [08-stream-joins.md](08-stream-joins.md) | Stream-static and stream-stream joins | lab 08 | 1 hr |
| [09-foreachbatch-merge.md](09-foreachbatch-merge.md) ⭐⭐ | Upserting a stream into Delta | lab 09 | 45 min |
| [10-what-is-cdc.md](10-what-is-cdc.md) ⭐ | Query-based vs log-based CDC | lab 10 | 30 min |
| [11-debezium-kafka.md](11-debezium-kafka.md) | Debezium envelope, keys, tombstones, connector config | lab 11 | 45 min |
| [12-applying-cdc-to-delta.md](12-applying-cdc-to-delta.md) ⭐⭐ | CDC MERGE by LSN, change data feed, `APPLY CHANGES` / `AUTO CDC` | lab 12 | 1 hr |
| [13-mini-project-realtime-revenue.md](13-mini-project-realtime-revenue.md) ⭐⭐ | **Mini project:** Kafka → bronze/silver/gold with CDC dimension, watermarks, restarts, verified totals | project | 2 hrs |
| [14-exercises.md](14-exercises.md) | 22 exercises | | |
| [15-solutions.md](15-solutions.md) | Solutions | | |
| [16-interview-questions.md](16-interview-questions.md) | 25 interview questions + rapid-fire | | |
| [17-practice-plan-and-checklist.md](17-practice-plan-and-checklist.md) | 5-day plan and roadmap checklist | | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (Java 17+).
2. `./kafka.sh start` starts the Chapter 13 cluster (downloads Kafka the first time). The first Spark run downloads the Delta and Kafka connectors (~1 min).
3. `./run_labs.sh` runs all 12 labs (~6 min) into `results/labs/`; or `python labs/lab_06_watermarks_late_data.py`.
4. `./run_local.sh` runs the 6 tests and the mini project.
5. `./kafka.sh stop` when done.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 4 L07: SCD types | Ch 16: scheduling availableNow jobs with Airflow |
| Ch 7: Delta MERGE, CDF, small files | Ch 20: streaming observability (lag, freshness, dropped rows) |
| Ch 9: DataFrames and window functions | Ch 22: real-time system design |
| Ch 12: incremental loads (query-based CDC) | Ch 25: Kappa vs Lambda, event-driven architecture |
| Ch 13: Kafka partitions, delivery semantics, compaction | |

## Key references
| Resource | Why |
|---|---|
| [Structured Streaming Programming Guide](https://spark.apache.org/docs/latest/streaming/index.html) ⚠️ VERIFY URL (moved in Spark 4.0 docs) | Everything in lessons 01–09 |
| [Spark + Kafka integration guide](https://spark.apache.org/docs/latest/streaming/structured-streaming-kafka-integration.html) ⚠️ VERIFY URL | Kafka source/sink options |
| [Delta Lake: table streaming reads and writes](https://docs.delta.io/latest/delta-streaming.html) | Delta as source/sink, idempotent writes |
| [Delta Lake: change data feed](https://docs.delta.io/latest/delta-change-data-feed.html) | Lesson 12 |
| [Debezium documentation](https://debezium.io/documentation/) | Lessons 10–11 |
| [Databricks: AUTO CDC / APPLY CHANGES](https://docs.databricks.com/aws/en/dlt/cdc) ⚠️ VERIFY URL | Lesson 12 declarative CDC |
