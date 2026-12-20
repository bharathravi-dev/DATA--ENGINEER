# 10: What CDC Is: Query-based vs Log-based ⭐

> The orders and restaurants live in an operational database (Postgres, MySQL). The lake needs every change to them, quickly, without hammering that database. Change Data Capture (CDC) is how. There are two ways to do it, and the difference is exactly what interviewers probe.

## What you'll learn
- Why full reloads stop working
- Query-based CDC (polling `updated_at`) and what it misses
- Log-based CDC (reading the WAL / binlog) and what it gives you
- How the lab simulates a database log with SQLite triggers

**Lab:** [project/labs/lab_10_what_is_cdc.py](project/labs/lab_10_what_is_cdc.py) · output in [results/labs/lab_10_what_is_cdc.txt](project/results/labs/lab_10_what_is_cdc.txt) · helpers in [project/pipeline/cdc.py](project/pipeline/cdc.py)

---

## 1. From full reload to CDC
| Approach | How | Breaks when |
|---|---|---|
| Full reload | `SELECT *` every night, overwrite | Tables get big; you need fresher than daily |
| Query-based CDC (incremental) | `WHERE updated_at > :last_watermark` (Ch 12 lesson 08) | Deletes, missed `updated_at`, intermediate states, load on the source |
| Log-based CDC | Read the database's transaction log | Needs log access and a connector to run |

## 2. Lab: the same changes, two methods
```
changes between two syncs: update 1 rating 4.3, update 1 rating 2.0, update 1 rating 4.5, delete 3, insert 4

query-based:
    (1, 'Dosa Corner', 'Pune', 4.5, '2026-03-01 10:00:06')
    (4, 'Momo Point', 'Pune', 4.0, '2026-03-01 10:00:07')
log-based (after LSN 3):
    lsn  4 op=u before=4.1 after=('Dosa Corner', 4.3)
    lsn  5 op=u before=4.3 after=('Dosa Corner', 2.0)
    lsn  6 op=u before=2.0 after=('Dosa Corner', 4.5)
    lsn  7 op=d before=3.9 after=None
    lsn  8 op=c before=None after=('Momo Point', 4.0)
```
| | Query-based | Log-based |
|---|---|---|
| Deletes | **Missed** (the row is gone; needs soft deletes) | Captured |
| Intermediate states | Missed (only the latest) | Every change, in commit order |
| Needs `updated_at` maintained by every writer | Yes | No |
| Load on source | Repeated queries | Reads the log, near zero |
| Latency | Poll interval | Seconds |
| Before image | No | Yes (with `REPLICA IDENTITY FULL` in Postgres) |
| Setup | A SQL query | Log access, replication slot, connector |

## 3. Where the log comes from
- **Postgres:** the write-ahead log (WAL) with `wal_level=logical`, read via a **replication slot** + publication (`pgoutput` plugin). The slot keeps WAL until the reader confirms it, so a dead connector fills the disk: monitor slot lag.
- **MySQL:** the binlog in `ROW` format with GTIDs.
- **SQL Server:** built-in CDC tables. **Oracle:** LogMiner / XStream / GoldenGate.
- **The lab:** SQLite has no readable log, so triggers write each change to a `changelog` table with an increasing **LSN** (log sequence number). Same information, runnable anywhere.

## 4. Interview answer
> "Query-based CDC polls for rows with a newer updated_at: simple, but it misses deletes and intermediate changes and loads the source. Log-based CDC reads the database's transaction log, so it captures every insert, update and delete in commit order with before and after images, at low latency and almost no source load. Debezium is the usual tool."

---

**Next:** [11: Debezium + Kafka](11-debezium-kafka.md)
