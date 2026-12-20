# 07: Real-Time Intelligence with KQL

> An **Eventhouse** holds KQL databases: a columnar, indexed, append-optimised store built for logs, telemetry and events (the same engine as Azure Data Explorer). You query it with **KQL**, a pipe language that is short to write and very fast on time series. The lab runs on the official Kusto emulator.

**Code:** [project/labs/lab_07_kql_eventhouse.py](project/labs/lab_07_kql_eventhouse.py) · **Output:** [results/lab_07_kql_eventhouse.txt](project/results/lab_07_kql_eventhouse.txt) (Kusto emulator)

---

## 1. The lab (12,000 app sessions on 2026-12-01)
```
1) ingested 31207 raw JSON records; update policy parsed 31205 into AppEvents (2 without an event name were left behind in RawEvents)
2) events by name: app_open 12000, view_menu 8429, add_to_cart 5094, checkout 3415, order_placed 2267
3) funnel by platform (sessions -> menu -> cart -> checkout -> ordered, conversion %; dcount estimate):
     android   6537 ->  4601 ->  2802 ->  1867 ->  1232   18.8%   dcount 6584
     ios       3601 ->  2524 ->  1540 ->  1036 ->   693   19.2%   dcount 3606
     web       1862 ->  1304 ->   752 ->   512 ->   342   18.4%   dcount 1862
   count_distinct matches Python exactly: True; dcount (HyperLogLog) is off by up to 0.7%
4) latest status with arg_max: {'delivered': 2260, 'refunded': 7}; materialized view OrderLatest: same
5) anomalies in checkouts per 10 minutes (the planted payment outage was 10:30-11:00 UTC):
     10:30Z  checkouts 12  flag -1
     10:40Z  checkouts 0   flag -1
     10:50Z  checkouts 0   flag -1
```

## 2. Ingest raw, parse with an update policy
```kql
.create table RawEvents (Raw: dynamic)
.create table AppEvents (Timestamp: datetime, SessionId: string, Platform: string, EventName: string, UserId: long, OrderId: long)
.create-or-alter function ParseRaw() {
    RawEvents
    | project Timestamp = todatetime(Raw.ts), SessionId = tostring(Raw.session), Platform = tostring(Raw.platform),
              EventName = tostring(Raw.event), UserId = tolong(Raw.user), OrderId = tolong(Raw.order_id)
    | where isnotempty(EventName)
}
.alter table AppEvents policy update
  @'[{"IsEnabled": true, "Source": "RawEvents", "Query": "ParseRaw()", "IsTransactional": true}]'
```
Every ingest into `RawEvents` runs `ParseRaw()` and appends the result to `AppEvents`: a bronze→silver step inside the database. Bad records stay in the raw table where you can find them.

## 3. KQL you must know
```kql
AppEvents | where Timestamp > ago(1h) | summarize n = count() by EventName | order by n desc
AppEvents | where EventName == "order_placed" | summarize orders = count() by bin(Timestamp, 1h)
AppEvents
| summarize Sessions = count_distinct(SessionId),
            Ordered  = count_distinctif(SessionId, EventName == "order_placed") by Platform
| extend Conversion = round(100.0 * Ordered / Sessions, 1)
OrderStatus | summarize arg_max(ChangedAt, *) by OrderId           // latest row per key (dedupe)
AppEvents | where EventName == "checkout"
| make-series n = count() default = 0 on Timestamp from datetime(2026-12-01 06:30) to datetime(2026-12-01 17:30) step 10m
| extend anomalies = series_decompose_anomalies(n, 2.5)
```
| SQL | KQL |
|---|---|
| `WHERE` | `where` |
| `GROUP BY` + aggregates | `summarize ... by` |
| `SELECT col AS x` | `project x = col` / `extend` adds columns |
| `ORDER BY ... LIMIT 10` | `top 10 by ...` |
| `ROW_NUMBER() ... = 1` | `arg_max(ts, *) by key` |
| `DATE_TRUNC('hour', ts)` | `bin(ts, 1h)` |
| `JOIN` | `join kind=inner (...) on key` (put the smaller table on the left) |

`dcount()` is a HyperLogLog estimate (6,584 vs 6,537 real android sessions here); use `count_distinct()` when the number goes on an invoice.

## 4. Materialized views, policies, shortcuts
- **Materialized view** `summarize arg_max(ChangedAt, *) by OrderId` keeps the latest state per order up to date as data arrives. Create it with `backfill=true` to include existing rows.
- **Retention policy** (how long data stays) and **caching policy** (how much stays on hot SSD): e.g. 365 days retained, 31 days hot.
- **OneLake availability:** turn it on and the KQL table is also written as Delta in OneLake, so Spark and Power BI can read it.
- **Shortcuts** let KQL query OneLake Delta tables; **query acceleration** for shortcuts caches and indexes them for KQL speed (a DP-700 topic: choose acceleration when the shortcut is queried often and needs low latency).

## 5. Real-Time Intelligence pieces
| Piece | Role |
|---|---|
| Eventstream | Ingest and route events (lesson 03) |
| Eventhouse / KQL database | Store and query |
| **Real-Time Dashboard** | KQL-backed tiles with auto-refresh down to seconds |
| **Activator** | Rules on streams or data ("checkouts per 10 min drop to 0 → Teams alert, start a pipeline") |
| Real-Time hub | Catalogue of streams in the tenant |
| Maps in Fabric | Geospatial views (GA 2026) |

## 6. When KQL, when Spark, when the warehouse?
KQL: high-volume append-only events, seconds of latency, time series, log search, ad hoc exploration. Spark: heavy transforms, joins with big lake tables, ML features. Warehouse: modelled, governed, SQL-first reporting. FoodRun uses all three: app events → Eventhouse; orders → lakehouse → warehouse.

## Check yourself
1. Why did 2 records stay only in `RawEvents`, and how would you alert on that?
2. Which KQL operator replaces `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ts DESC) = 1`?
3. The finance team wants exact unique users per day. Which function, and why not `dcount`?

---

**Next:** [08: Power BI, Direct Lake and Semantic Models](08-power-bi-direct-lake-semantic-models.md)
