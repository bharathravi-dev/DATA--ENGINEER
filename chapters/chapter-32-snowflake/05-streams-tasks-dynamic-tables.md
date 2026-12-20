# 05: Streams, Tasks and Dynamic Tables

> Snowflake's built-in way to process only what changed. A **stream** tracks changes to a table, a **task** runs SQL on a schedule or a DAG, and a **dynamic table** lets you just write the SELECT and a freshness target.

**Code:** [project/labs/lab_05_streams_tasks_sim.py](project/labs/lab_05_streams_tasks_sim.py) (the rules, simulated) · real SQL: [project/snowflake_sql/05_streams_tasks_dynamic_tables.sql](project/snowflake_sql/05_streams_tasks_dynamic_tables.sql)

---

## 1. Streams
A stream is an **offset** on a table's version history, plus metadata columns. It stores no data.
```
1) after insert of 1,2 and update of 1: [(1, 'delivered', 'INSERT', False), (2, 'placed', 'INSERT', False)]
   SELECT again, offset unchanged:       2 rows
2) MERGE INTO fact FROM stream consumed 2 rows; stream now has data: False
3) update of 2 and delete of 1:          [(1, 'delivered', 'DELETE', False), (2, 'placed', 'DELETE', True), (2, 'cancelled', 'INSERT', True)]
```
| Rule | Consequence |
|---|---|
| A stream shows the **net** change since its offset | Insert-then-update in one window is a single INSERT of the final row |
| An update = DELETE + INSERT pair with `METADATA$ISUPDATE = TRUE` | Filter `METADATA$ACTION = 'INSERT'` to get new values |
| `SELECT` doesn't move the offset | You can look without consuming |
| A **committed DML** that reads the stream moves it | Consume in the same transaction as your MERGE; one stream per consumer |
| Types: standard, `APPEND_ONLY` (inserts only, cheaper), `INSERT_ONLY` (external/Iceberg tables) | Use append-only for event logs |
| A stream goes **stale** if not consumed within the table's retention (extended up to 14 days) | Consume regularly or recreate and backfill |

## 2. Tasks
```sql
CREATE TASK core.merge_orders WAREHOUSE = wh_transform SCHEDULE = '5 MINUTE'
  WHEN SYSTEM$STREAM_HAS_DATA('raw.order_events_stream')
AS MERGE INTO core.orders ... FROM raw.order_events_stream ...;
ALTER TASK core.merge_orders RESUME;
```
```
4) task WHEN SYSTEM$STREAM_HAS_DATA, every minute:
   minute 0 RUN 3
   minute 1 SKIPPED (no warehouse started) 0
   minute 2 SKIPPED (no warehouse started) 0
   minute 3 RUN 1
```
| Feature | Note |
|---|---|
| `SCHEDULE` | Interval or `USING CRON 0 6 * * * Asia/Kolkata` |
| `AFTER other_task` | Task graphs (DAGs) with a root task; `FINALIZE` task for cleanup |
| `WHEN` condition | Evaluated by cloud services: no warehouse cost when false |
| Serverless tasks | Omit `WAREHOUSE`; Snowflake sizes compute |
| Created **suspended** | Forgetting `RESUME` is the #1 "my task never ran" cause |
| Observability | `TASK_HISTORY()`, error integrations for alerts |

## 3. Dynamic tables
```sql
CREATE DYNAMIC TABLE marts.daily_city_revenue TARGET_LAG = '10 minutes' WAREHOUSE = wh_transform
AS SELECT event_ts::DATE AS order_day, city, SUM(IFF(status = 'delivered', amount, 0)) AS net_revenue
   FROM core.orders GROUP BY ALL;
```
Snowflake works out the dependency graph and refreshes **incrementally** when the query allows it (`REFRESH_MODE = AUTO` chooses; check `refresh_mode_reason`), otherwise fully. `TARGET_LAG = DOWNSTREAM` refreshes only when something downstream needs it.

## 4. Which to use
| Need | Choose |
|---|---|
| Declarative pipeline of SELECTs, minutes of lag OK | **Dynamic tables** |
| Custom logic: MERGE with conditions, SCD2, procedures, external calls | **Stream + task** |
| Cross-system orchestration (APIs, Spark, dbt, notifications) | **Airflow / Dagster** calling Snowflake |
| dbt project | dbt models (can materialize as dynamic tables) |
| Seconds of latency | Snowpipe Streaming + dynamic tables with a short lag, or a streaming engine (Ch 35) |

## Check yourself
1. You ran `SELECT * FROM stream` twice and got the same rows both times. Why, and what actually advances the stream?
2. Your task never ran. First thing to check?
3. When can't a dynamic table refresh incrementally?

---

**Next:** [06: Performance: Pruning, Clustering, Caches and Warehouse Sizing](06-performance-and-pruning.md)
