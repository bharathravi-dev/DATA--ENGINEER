# 05: Design: CDC from an OLTP Database into a Lakehouse

> "Replicate the orders and restaurants tables from Postgres into the lakehouse, within minutes, without hurting production." CDC questions test ordering, deletes, idempotency, initial snapshots, schema changes and history.

**Lab:** [project/labs/lab_04_cdc_into_lakehouse.py](project/labs/lab_04_cdc_into_lakehouse.py) · output [results/labs/lab_04_cdc_into_lakehouse.txt](project/results/labs/lab_04_cdc_into_lakehouse.txt) · deeper hands-on: Ch 14 (Structured Streaming + CDC)

---

## 1. Clarify
- Tables: orders (high churn), restaurants, customers (PII). ~50M changes/day ≈ 600/s, peaks ~2,500/s.
- Freshness: 5 minutes. Need current state **and** history (SCD2) for some tables.
- Production DB must not be loaded by analytics queries. Deletes must propagate (GDPR/DPDP).

## 2. Why log-based CDC
| Approach | Pros | Cons |
|---|---|---|
| Full dump nightly | trivial | heavy on the DB, day-old, no deletes in between |
| Query by `updated_at > last_run` | simple | misses deletes, misses rows with wrong `updated_at`, loads the DB |
| **Log-based CDC** (Debezium, AWS DMS, Datastream, Fivetran/Qlik) | reads the WAL/binlog: every insert, update, delete, in order, low DB load | more moving parts; WAL retention and replication slots to manage |

## 3. Design
```
Postgres (logical replication slot) -> Debezium (Kafka Connect) -> Kafka topics per table (key = primary key)
   -> stream job: parse envelope (op, before, after, source.lsn, ts_ms)
       -> bronze.cdc_<table> (append every change, keep forever)          -> SCD2 history tables
       -> silver.<table> (MERGE latest change per key by LSN, tombstones for deletes)
   initial load: Debezium snapshot (or a bulk export) + the stream from the snapshot's LSN
```

## 4. Deep dives
**Ordering by LSN, not arrival.** Keyed Kafka partitions keep per-key order, but redeliveries, connector restarts and re-partitioning break it. The lab shuffles 5,300 events (300 duplicates) into 6 batches:
```
naive: 408 rows differ from the source
MERGE by LSN with tombstones: 0 rows differ from the source
after a full replay: 0 rows differ
```
The apply keeps the latest change per key **within the batch**, then MERGEs only if its LSN is newer than the row's `_lsn`.

**Deletes as tombstones.** A hard delete followed by an older, late update would resurrect the row. Keep `_deleted = true` with the LSN, filter it out in a view, purge tombstones after the maximum lateness (e.g. 7 days). Exercise 9 covers delete-then-reinsert of the same key.

**Idempotency** falls out of the LSN check: replaying any batch changes nothing. That's what lets you restart a consumer from an old offset safely.

**History (SCD2).** Bronze keeps every change; SCD2 is a window function over it (`valid_to = next change's LSN/timestamp`). The lab builds 4,878 versions. Databricks `APPLY CHANGES` / `AUTO CDC` with `SEQUENCE BY` and `STORED AS SCD TYPE 2` does this for you (Ch 14).

**Initial snapshot + stream.** Take a consistent snapshot, record its LSN, apply the stream from that LSN. Debezium does it with `snapshot.mode`; for huge tables use incremental snapshots (chunks by primary key) so you don't hold a long transaction.

**Schema changes.** Debezium emits new columns automatically; with Avro + registry, adding a nullable column is backward compatible. Renames and type changes need coordination: a data contract with the app team (Ch 25), and silver `MERGE` with schema evolution for additive changes only.

## 5. Failure handling, cost, security, monitoring
- **Failures:** connector restarts resume from stored offsets; if Kafka retention is exceeded, re-snapshot. Watch replication-slot lag: a stuck slot makes Postgres keep WAL and can fill its disk (a real production incident).
- **Cost:** Kafka + Connect + an always-on (or frequent `availableNow`) stream; small compared with the value of fresh data.
- **Security:** PII columns masked in silver views; Debezium's DB user has replication rights only; topics encrypted, ACLs per consumer.
- **Monitoring:** source-to-lake lag (`now - max(source ts)`), slot lag in bytes, row-count reconciliation vs source daily, rejected/DLQ events.

## 6. Follow-ups
- *"The source DB is MySQL/Oracle/SQL Server?"* Same pattern: binlog / LogMiner/XStream / CT; the ordering key changes (binlog file+position, SCN).
- *"Exactly-once into the lake?"* At-least-once delivery + idempotent MERGE by LSN = effectively once.
- *"Hard deletes for GDPR?"* Tombstones in silver, then a physical delete + VACUUM (Ch 20 lesson 07); bronze needs the same erasure.

## Check yourself
1. Why does "updated_at > last run" miss deletes?
2. Explain how a late update can resurrect a deleted row, and the fix.
3. How do you combine an initial snapshot with the change stream without gaps or duplicates?
4. Which production incident can a stuck replication slot cause?

---

**Next:** [06: Design: A Data Warehouse for an E-commerce Company](06-ecommerce-data-warehouse.md)
