# 15: Solutions

Exercises 1–6 are checked against plain Python by [project/solutions/solutions.py](project/solutions/solutions.py): `Summary: 6 of 6 exercises check out`.

---

## 1. Top 2 SKUs per city
```sql
WITH u AS (SELECT city, sku, SUM(qty) AS units FROM dbo.order_items GROUP BY city, sku),
     r AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY city ORDER BY units DESC, sku) AS rn FROM u)
SELECT city, sku, units FROM r WHERE rn <= 2 ORDER BY city, rn;
```
```
Bengaluru  chicken biryani    193
Bengaluru  masala dosa        186
Chennai    masala dosa        185
Chennai    filter coffee      172
Hyderabad  veg biryani        185
Hyderabad  gulab jamun        183
Pune       idli               166
Pune       veg biryani        166
```
Pune shows why the tie-break matters: idli and veg biryani both have 166. `RANK()` would return both as rank 1 and possibly a third row; `ROW_NUMBER()` with `sku` as a tie-break is deterministic.

## 2. Revenue share with AT TIME ZONE
```sql
SELECT city, SUM(qty * price) AS revenue,
       CAST(100.0 * SUM(qty * price) / SUM(SUM(qty * price)) OVER () AS DECIMAL(5,1)) AS share
FROM dbo.order_items
WHERE status = 'delivered'
  AND CAST(placed_at AT TIME ZONE 'UTC' AT TIME ZONE 'India Standard Time' AS DATE) BETWEEN '2026-12-01' AND '2026-12-07'
GROUP BY city ORDER BY revenue DESC;
```
```
Bengaluru  ₹194,266.00   25.8%
Hyderabad  ₹190,186.00   25.2%
Chennai    ₹184,983.00   24.5%
Pune       ₹184,475.00   24.5%
```
The first `AT TIME ZONE 'UTC'` tells SQL Server the stored value is UTC; the second converts to IST. One `AT TIME ZONE` alone would just *label* the time as IST without shifting it. For big tables, store an IST date column instead of converting in the WHERE clause, so filters stay sargable.

## 3. KQL per IST day
```kql
ExOrders
| where Status == 'delivered'
| summarize Orders = count(), Revenue = round(sum(Amount), 2)
    by Day = format_datetime(datetime_utc_to_local(PlacedAt, 'Asia/Kolkata'), 'yyyy-MM-dd')
| order by Day asc
```
```
2026-12-01   153 orders  ₹126,399.00
2026-12-02   139 orders  ₹105,341.00
...
2026-12-07   143 orders  ₹115,415.00
```
Grouping by `bin(PlacedAt, 1d)` would cut days at UTC midnight (05:30 IST) and move late-night orders to the wrong day.

## 4. Busiest IST hours
```kql
ExOrders
| extend LocalHour = datetime_part('hour', datetime_utc_to_local(PlacedAt, 'Asia/Kolkata'))
| summarize Orders = count() by LocalHour | top 3 by Orders desc
```
`22:00 IST 189`, `21:00 IST 178`, `20:00 IST 175`: dinner rush.

## 5. Undo a bad UPDATE with RESTORE
```python
DeltaTable(path).update(updates={"status": "'cancelled'"})   # the mistake: {'cancelled': 1051}
DeltaTable(path).restore(0)                                   # back to {'cancelled': 80, 'delivered': 971}
# history: v2 RESTORE, v1 UPDATE, v0 WRITE
```
Spark SQL: `RESTORE TABLE orders TO VERSION AS OF 0` (or `TIMESTAMP AS OF`). Restore is itself a new version, so you can undo the undo. It only works while the old files exist: VACUUM retention is your recovery window. In a Fabric Warehouse use time travel to read the old state (`OPTION (FOR TIMESTAMP AS OF ...)`) or restore a warehouse snapshot/restore point.

## 6. Finance role
```sql
CREATE TABLE dbo.customers (customer_id INT PRIMARY KEY, city NVARCHAR(30),
                            phone VARCHAR(15) MASKED WITH (FUNCTION = 'default()'));
CREATE ROLE finance;
GRANT SELECT ON dbo.customers TO finance;     -- no INSERT/UPDATE/DELETE
ALTER ROLE finance ADD MEMBER priya;
```
`priya (finance): 50 customers, 4 cities, phone shown as 'xxxx', UPDATE denied`. Grant to a role (in Fabric: an Entra group), never to individuals.

## 7. Choosing the ingestion tool
| Case | Choice | Why not the others |
|---|---|---|
| (a) 3 Azure SQL tables, near real time | **Mirroring** | Continuous, no pipeline to run; Copy job is scheduled; notebooks are overkill |
| (b) 400 on-prem tables nightly | **Metadata-driven pipeline** (Lookup → ForEach → Copy with gateway → notebook MERGE), or Mirroring for SQL Server if latency matters and the source supports it | 400 Copy jobs are unmanageable; Dataflow Gen2 doesn't scale to this |
| (c) Analyst, monthly Excel | **Dataflow Gen2** (or shortcut transformation for Excel to Delta) | Low-code, owned by the analyst |
| (d) 50 GB/day nested JSON from an API | **Pipeline** (Web/Copy to `Files/`) + **notebook** to flatten | Dataflow Gen2 struggles with volume and nesting |

## 8. Workspaces and roles
Three workspaces per domain (`orders-dev`, `orders-test`, `orders-prod`) on separate capacities for prod vs non-prod. Engineers: Contributor on dev, Viewer on test, nothing on prod (changes go through deployment pipelines or fabric-cicd run by a service principal). Analysts: ReadData on the prod gold warehouse/SQL endpoint and Build on certified semantic models, no workspace role (so they can't bypass RLS via Spark). Regional managers: the Power BI app audience, with RLS by region. Finance: ReadData + UNMASK on payment columns. Support: masked PII. Use Entra groups for all of it; admin via Privileged Identity Management with time limits.

## 9. 9 AM slowdown on one F64
Diagnosis: Capacity Metrics app shows interactive CU (report queries) peaking at 9 AM on top of background jobs (notebooks, refreshes) still smoothing from the night, so the capacity throttles. Fixes, cheapest first:
1. Move refreshes and notebook runs so they finish before 8 AM; stop refreshing models nobody opens.
2. Fix the heaviest items: OPTIMIZE/V-Order gold tables, remove SQL views causing DirectQuery fallback, simplify the worst DAX measures (Capacity Metrics lists the top items).
3. Turn on **surge protection** to cap background work so interactive users win.
4. Split capacities: a separate F-SKU for engineering (can be paused off-hours) and one for BI; or scale up the BI capacity for the morning window with the Azure API and back down later.

## 10. Payment outage alert
App → Event Hubs (or Eventstream custom endpoint) → Eventstream → Eventhouse table `AppEvents` (seconds of latency). Activator rule on a KQL query run every minute:
```kql
AppEvents
| where Timestamp > ago(15m) and EventName in ("checkout", "order_placed")
| summarize Checkouts = countif(EventName == "checkout"), Orders = countif(EventName == "order_placed") by bin(Timestamp, 1m)
| extend Ratio = todouble(Orders) / Checkouts
| where Timestamp > ago(3m) and (Checkouts == 0 or Ratio < 0.3)
```
Alert when the condition holds for 2 consecutive minutes (avoid flapping), send to the payments Teams channel with a link to a Real-Time Dashboard showing `series_decompose_anomalies` (lab 07). Compare against the same minute last week if traffic is seasonal; a plain threshold fires every night at 3 AM when traffic is naturally low, so add a minimum-traffic condition.

## 11. Synapse + ADF to Fabric migration
1. **Inventory:** dedicated pool tables (sizes, distributions), stored procedures, views, ADF pipelines and data flows, Power BI datasets and their sources, consumers and SLAs.
2. **Land first:** shortcut or copy the ADLS data into OneLake; recreate tables in a Fabric Warehouse with the migration assistant (DACPAC import); drop distribution/index syntax.
3. **Rewrite gaps:** triggers, materialized views, recursive CTEs, enforced constraints → pipeline steps or lakehouse tables; mapping data flows → notebooks or Dataflow Gen2; review identity and MERGE usage.
4. **Pipelines:** migrate ADF pipelines (or mount the ADF factory first), replace linked services with Fabric connections and the gateway.
5. **Parallel run:** both platforms load for 2–4 weeks; automated reconciliation per table (row counts, sums by day and key, sample hashes) and per report (KPI values).
6. **Cut over** per domain: repoint semantic models (to Direct Lake where possible), freeze Synapse writes, final reconcile, switch, keep Synapse read-only for a rollback window, then decommission.
7. Track capacity sizing from the parallel run, not from guesses.

## 12. Real trial
Not run here. Expect the same row counts and totals as the local labs, since the generator is seeded; differences point at time zones, file layout or permissions. Note CU used per step in the Capacity Metrics app, and delete the resource group and trial items afterwards.

## 18. Runtime 2.0 and lake views
Answers to the *Try it* exercises in [lesson 18](18-fabric-runtime-2-and-materialized-lake-views.md). Answers 1 and 2 were checked on local Spark 4.0.

1. **R107 `₹1,20,000`, 500 orders.** `regexp_replace` strips the `₹` and both commas (Indian digit grouping doesn't matter, because every comma is removed), leaving `120000`. The fixed query shows payout `120000.00` and per_order `240.00`. The scan counts it as a bad amount, because a plain `try_cast` of `₹1,20,000` is NULL, so after this change the scan says 3 bad amounts out of 7 rows. That is the point of scanning first: it finds rows the fix can recover as well as rows it can't.
2. **`variant_get(payload, '$.city', 'int')`** stops the query with `INVALID_VARIANT_CAST: The variant value "Pune" cannot be cast into "INT"`. The path exists, but the value isn't a number. **`try_variant_get`** returns NULL for every row instead. A path that doesn't exist (for example `'$.items[1].sku'` on a one-item order) gives NULL from both functions.
3. **Refresh order:** `silver.orders_clean` first. Then `gold.daily_city_sales` and `gold.city_status_counts`, which both read only silver, so they can run at the same time. `gold.city_dashboard` runs last, because it reads both gold views. Fabric works this order out from the view definitions, so you don't schedule it by hand. If `orders_clean` fails (for example with `ON MISMATCH FAIL`), the three views below it are not refreshed and keep their last good data.

---

**Next:** [16: Interview Questions](16-interview-questions.md)
