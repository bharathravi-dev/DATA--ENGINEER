# 07: CDC and the Streaming Lakehouse

> Flink can read database changes directly (**Flink CDC**: a consistent snapshot, then the transaction log) and write them into lakehouse tables that accept upserts and deletes (**Apache Paimon**, Iceberg, Delta). That gives minute-fresh tables without a Kafka Connect cluster. Ch 14 did CDC with Debezium and Kafka; this is the Flink-native path.

**Code:** [project/labs/lab_07_cdc_to_paimon.py](project/labs/lab_07_cdc_to_paimon.py) · **Output:** [results/lab_07_cdc_to_paimon.txt](project/results/lab_07_cdc_to_paimon.txt) (Postgres 17 + Flink CDC 3.7 + Paimon 2.1)

---

## 1. The lab
```
1) snapshot phase: Postgres 200 orders ₹77,800.00 -> Paimon 200 orders ₹77,800.00: True
2) app changes while the job runs: {'inserted': 30, 'refunded': 5, 'delivered_now': 10, 'deleted': 2}
   Postgres 228 orders ₹85,372.00, refunded 5, placed 20
   Paimon   228 orders ₹85,372.00, refunded 5, placed 20  -> equal: True
   row-by-row comparison of all 228 rows: True
3) Paimon snapshots so far: 6 {'APPEND': 6}: one APPEND per checkpoint that had data
   audit_log, rows by change kind (deletes stay as -D records until compaction): {'+I': 213, '+U': 15, '-D': 2}
4) cancelled the CDC job; the replication slot keeps the WAL position, so a restart resumes where it stopped
```

## 2. The pipeline
```sql
CREATE TEMPORARY TABLE pg_orders (order_id BIGINT, city STRING, status STRING, amount DECIMAL(10,2),
  updated_at TIMESTAMP(3), PRIMARY KEY (order_id) NOT ENFORCED
) WITH ('connector' = 'postgres-cdc', 'hostname' = '...', 'database-name' = 'foodrun', 'schema-name' = 'public',
        'table-name' = 'orders', 'slot.name' = 'flink_lab07', 'decoding.plugin.name' = 'pgoutput',
        'scan.incremental.snapshot.enabled' = 'true');

CREATE CATALOG lake WITH ('type' = 'paimon', 'warehouse' = 's3://foodrun-lake/paimon');
CREATE TABLE lake.foodrun.orders (... PRIMARY KEY (order_id) NOT ENFORCED)
  WITH ('bucket' = '2', 'changelog-producer' = 'input');

INSERT INTO lake.foodrun.orders SELECT * FROM pg_orders;      -- commits on every checkpoint
```
**The failure worth remembering:** the first run copied the snapshot and then restarted in a loop on the first UPDATE, with `The "before" field of UPDATE/DELETE message is null`. Postgres only logs the primary key of the old row by default. Fix: `ALTER TABLE orders REPLICA IDENTITY FULL` (or the connector's `'changelog-mode' = 'upsert'`, which doesn't need before-images).

## 3. Flink CDC
| Feature | What it means |
|---|---|
| Incremental snapshot | Reads the existing table in parallel chunks without locks, then switches to the log, with exactly-once handoff |
| Sources | MySQL, Postgres, Oracle, SQL Server, MongoDB, Db2, and more |
| SQL connectors | One table per source (as in the lab) |
| **YAML pipelines** (Flink CDC 3.x) | Whole-database sync with schema evolution: `source: mysql`, `sink: paimon / starrocks / doris / kafka / iceberg`, table routing, transforms |
| Postgres needs | `wal_level=logical`, a replication slot per job, a publication, REPLICA IDENTITY FULL for before-images |

Operational rules: monitor replication slot lag (an abandoned slot makes Postgres keep WAL forever and fills the disk); drop slots of decommissioned jobs; size `max_replication_slots`.

## 4. Lakehouse table formats for streaming
| Format | Streaming writes | Upserts/deletes | Strength |
|---|---|---|---|
| **Apache Paimon** | Native, designed with Flink; LSM tree per bucket | Primary-key tables with merge engines (deduplicate, partial-update, aggregation, first-row) | Minute-level freshness, changelog for downstream streaming reads |
| **Apache Iceberg** | Flink sink commits per checkpoint | v2 equality deletes, v3 deletion vectors | Broadest engine support (Spark, Trino, Snowflake, BigQuery) |
| **Delta Lake** | Flink Delta connector | Yes | Databricks ecosystem |
| **Apache Fluss** | Streaming storage for real-time analytics; lakehouse tiering to Paimon/Iceberg | PK tables, lookups | Delta joins, sub-second reads; incubating |

Paimon details used in this chapter:
- **Merge engine** `deduplicate` (default): the newest row per key wins.
- **`sequence.field`**: decide "newest" by a column, not arrival. The mini project's 8 resent old events would have overwritten newer statuses without it.
- **`changelog-producer`**: `input` passes CDC changes through, `lookup`/`full-compaction` generate a complete changelog for downstream streaming readers.
- System tables: `$snapshots`, `$audit_log`, `$files`, `$options` for debugging.
- Batch engines (Spark, Trino, StarRocks, Doris) query the same tables; Python can read them with `pypaimon`.

## 5. When to use Kafka in the middle
| Direct CDC → lake (this lab) | CDC → Kafka → many consumers (Ch 14) |
|---|---|
| One consumer (the lakehouse) | Many consumers (search index, cache, lake, microservices) |
| Fewer moving parts | Replay from Kafka without touching the database |
| Each new consumer adds a replication slot | One slot, fan-out in Kafka |

## Check yourself
1. Why did the job fail on the first UPDATE, and what are the two fixes?
2. How does Paimon decide which row wins when two updates for an order arrive out of order?
3. FoodRun wants Postgres orders in the lake within 2 minutes *and* in Elasticsearch and Redis. Direct Flink CDC or Kafka in the middle?

---

**Next:** [08: Running Flink in Production](08-operations-and-tuning.md)
