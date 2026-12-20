# 06: Flink SQL: Changelogs, Deduplication and Streaming Joins

> Flink SQL treats a stream as a table that keeps changing. Some queries only append rows; others **update** earlier results, so their output is a **changelog** (+I insert, −U retract old, +U new value, −D delete). Knowing which queries produce which, and which joins keep state forever, is the core Flink SQL skill.

**Code:** [project/labs/lab_06_sql_joins_changelog.py](project/labs/lab_06_sql_joins_changelog.py) · **Output:** [results/lab_06_sql_joins_changelog.txt](project/results/lab_06_sql_joins_changelog.txt)

---

## 1. The lab
```
1) GROUP BY city on a stream emitted 718 changelog rows: {'+I': 4, '+U': 357, '-U': 357}
   applying them gives the final counts {'Bengaluru': 127, 'Chennai': 93, 'Hyderabad': 82, 'Pune': 59}; matches Python: True
2) ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY proctime) = 1: 1030 events kept of 1049 (distinct event_ids: 1030) -> True
3) interval join placed -> delivered within 45 min: 311 orders on time {...}; matches Python: True
4) temporal join FOR SYSTEM_TIME AS OF o.ts: 352 orders priced; commission ₹28,130.93
   orders per (city, rate): Bengaluru 15%: 29, Bengaluru 18%: 97, Chennai 18%: 90, Hyderabad 18%: 79, Pune 18%: 31, Pune 22%: 26
   every order got the rate valid at its own event time: True
```

## 2. Append vs changelog
| Query | Output | Sink must be |
|---|---|---|
| Filter, project, window aggregation (TUMBLE/HOP...), interval join, temporal join | Append-only | Anything (Kafka, files) |
| `GROUP BY` without a window, regular join, Top-N, dedup keeping the *last* row | Updates (changelog) | Upsert-capable: `upsert-kafka`, JDBC with a primary key, Paimon/Iceberg/Delta PK tables |

A plain `GROUP BY city` produced 718 rows for 361 events: every event retracted the old count and inserted a new one. `upsert-kafka` (exercise 6) writes only the latest value per key: 352 messages, and a compacted topic keeps just one per city.

## 3. Deduplication
```sql
SELECT * FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY pt ASC) AS rn   -- pt = PROCTIME()
  FROM raw_events) WHERE rn = 1
```
Keep-first on processing time is append-only and cheap. Keep-last (`ORDER BY ts DESC`) emits updates. State holds every key seen, so set `table.exec.state.ttl` to the longest duplicate gap you expect (for example 1 hour).

## 4. The streaming joins
| Join | Syntax | State | Use |
|---|---|---|---|
| **Regular** | `a JOIN b ON a.k = b.k` | Both sides forever (unless TTL) | Small, bounded tables only |
| **Interval** | `... AND b.ts BETWEEN a.ts AND a.ts + INTERVAL '45' MINUTE` | Only the interval | Event to event: placed → delivered, impression → click |
| **Temporal** (event time) | `JOIN rates FOR SYSTEM_TIME AS OF o.ts` | Versions of the right side | The price/rate/FX valid at the event's time |
| **Lookup** | `JOIN dim FOR SYSTEM_TIME AS OF o.proc_time` with a JDBC/HBase/Redis connector | None (cache optional) | Enrich from a database at processing time |
| Window join | Join on `window_start, window_end` of two windowed tables | Per window | Compare two streams per window |
| **Delta join** (2.1+) | Regular join rewritten to look up the other side's indexed storage (e.g. Apache Fluss) | Almost none | Huge two-sided joins without huge state |

The **interval LEFT JOIN** also detects absence: rows of the left side with no match within the interval come out with NULLs once the watermark passes. The mini project uses it for SLA alerts in pure SQL.

## 5. Temporal join on a versioned table
The right side must have a primary key and event time: a **versioned table**. Lab 06 builds one from Debezium-format change events in Kafka:
```sql
CREATE TABLE city_fees (city STRING, fee_pct DOUBLE, updated_at TIMESTAMP(3),
  PRIMARY KEY (city) NOT ENFORCED, WATERMARK FOR updated_at AS updated_at
) WITH ('connector' = 'kafka', 'topic' = 'city_fees', 'format' = 'debezium-json', ...);

SELECT o.order_id, f.fee_pct, o.amount * f.fee_pct / 100 AS fee
FROM orders o JOIN city_fees FOR SYSTEM_TIME AS OF o.ts AS f ON o.city = f.city;
```
Pune orders before 14:00 UTC got 18%, after it 22%: 31 and 26 orders. A regular join would have priced every order at the *current* rate, which is wrong for any historical replay.

## 6. SQL features worth knowing
- `MATCH_RECOGNIZE` for complex event patterns (three failed payments then a success within 10 minutes).
- `OVER` windows with `RANGE BETWEEN INTERVAL ... PRECEDING` for per-event rolling metrics (exercise 5).
- Window Top-N (exercise 3), window deduplication.
- **Materialized tables** (`CREATE MATERIALIZED TABLE ... FRESHNESS = INTERVAL '1' MINUTE`): declare the result and freshness; Flink chooses streaming or scheduled batch.
- **Process table functions** for stateful custom logic callable from SQL.
- `EXPLAIN CHANGELOG_MODE SELECT ...` shows which operators produce updates.

## Check yourself
1. Why can't you write `SELECT city, COUNT(*) ... GROUP BY city` into a plain Kafka topic sink?
2. Which join for: (a) attach the restaurant's name from Postgres, (b) price each order at the FX rate valid then, (c) match ad clicks to impressions within 30 minutes?
3. A regular join between orders and payments ran for a month and the job now needs 400 GB of state. Fix it.

---

**Next:** [07: CDC and the Streaming Lakehouse](07-cdc-and-streaming-lakehouse.md)
