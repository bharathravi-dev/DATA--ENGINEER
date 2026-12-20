# 04: Transformations: QUALIFY, MERGE and SCD2

> The SQL you write most in Snowflake: dedupe with QUALIFY, upsert with MERGE, keep history with SCD2. Each must be safe to rerun.

**Code:** [project/labs/lab_04_merge_qualify_scd2.py](project/labs/lab_04_merge_qualify_scd2.py)

---

## 1. QUALIFY: filter on a window function
```sql
SELECT ... FROM raw.order_events
QUALIFY ROW_NUMBER() OVER (PARTITION BY v:order_id ORDER BY v:event_ts DESC) = 1   -- newest event per order
```
Same as wrapping in a subquery with `WHERE rn = 1`, but shorter. The raw log: 1,488 events, 726 orders, 14 exact duplicates.

## 2. MERGE: current state, rerun-safe
```sql
MERGE INTO core.orders t USING (<latest event per order>) s ON t.order_id = s.order_id
WHEN MATCHED AND s.event_ts > t.event_ts THEN UPDATE SET status = s.status, event_ts = s.event_ts
WHEN NOT MATCHED THEN INSERT (...) VALUES (...);
```
```
MERGE #1 (inserted, updated): (726, 0)   MERGE #2, same input: (0, 0)
STATUS     ORDERS  VALUE
cancelled  52      67609.35
delivered  652     776601.82
refunded   22      21592.29
```
| Rule | Why |
|---|---|
| Dedupe the source first (QUALIFY) | MERGE fails with "duplicate row detected" if two source rows match one target row (`ERROR_ON_NONDETERMINISTIC_MERGE`) |
| Guard updates (`s.event_ts > t.event_ts`) | Replays and late, older events can't overwrite newer state |
| Prefer MERGE over DELETE + INSERT | One atomic statement; fewer rewritten micro-partitions |

## 3. SCD type 2: two statements in one transaction
```sql
-- close changed rows
MERGE INTO core.customers_scd2 t USING raw.customers_changes s
ON t.customer_id = s.customer_id AND t.is_current
WHEN MATCHED AND t.city <> s.city THEN UPDATE SET is_current = FALSE, valid_to = s.changed_at;
-- open new versions (new customers and the ones just closed)
INSERT INTO core.customers_scd2 (customer_id, city, valid_from, valid_to, is_current)
SELECT s.customer_id, s.city, s.changed_at, NULL, TRUE
FROM raw.customers_changes s
LEFT JOIN core.customers_scd2 t ON t.customer_id = s.customer_id AND t.is_current
WHERE t.customer_id IS NULL;
```
```
CUSTOMER_ID  CITY       VALID_FROM           VALID_TO             IS_CURRENT
1            Bengaluru  2026-11-30 00:00:00  2026-12-04 10:00:00  False
1            Pune       2026-12-04 10:00:00  None                 True
301          Hyderabad  2026-12-04 11:00:00  None                 True
scd2 rows 304, current rows 301 (301 customers, 3 moved)       ← batch run twice, no extra versions
```
Wrap both in `BEGIN ... COMMIT` so readers never see a customer with no current row. Alternatives: the single-MERGE "staged union" trick (Ch 31 lesson 06), **dbt snapshots** (Ch 17), or a stream on the source table feeding this MERGE (lesson 05).

## 4. Snowflake SQL worth knowing
| Feature | Example |
|---|---|
| `IFF`, `DIV0`, `NULLIFZERO` | `DIV0(revenue, orders)` returns 0 instead of an error |
| `COUNT_IF`, `SUM(IFF(...))` | Conditional aggregation |
| `GROUP BY ALL` | Group by every non-aggregate column |
| `EXCLUDE` / `RENAME` in SELECT | `SELECT * EXCLUDE (raw_json)` |
| `PIVOT` / `UNPIVOT` | Wide ↔ long |
| `MATCH_RECOGNIZE` | Pattern matching over ordered rows (sessions, funnels) |
| `ASOF JOIN` | Nearest earlier row (prices, FX rates) |
| `INSERT OVERWRITE` | Atomic replace of a table's contents |
| `CREATE TABLE ... CLONE` | Zero-copy copy for tests (lesson 09) |

## Check yourself
1. What error do you get if the MERGE source has two rows for one key, and how do you prevent it?
2. Why does the SCD2 INSERT find closed customers with `t.customer_id IS NULL`?
3. Rewrite `WHERE rn = 1` subqueries with QUALIFY.

---

**Next:** [05: Streams, Tasks and Dynamic Tables](05-streams-tasks-dynamic-tables.md)
