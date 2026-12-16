# More Scenarios 03: The Warehouse Bill Doubled

> "Snowflake/BigQuery/Databricks spend is up 5× this month. Find out why by tomorrow." Cost incidents are solved with the query history, not with guesses.

**Lab:** [../project/labs/more_03_warehouse_cost_spike.py](../project/labs/more_03_warehouse_cost_spike.py) · output [../project/results/more/more_03_warehouse_cost_spike.txt](../project/results/more/more_03_warehouse_cost_spike.txt)

---

## 1. The reproduction
```
day 1-11 avg: 2.4  day 12-30 avg: 15.3
bi_service     SELECT * FROM silver.orders WHERE ... (live ops tile runs 27,360  credits    246.0
analyst_a      SELECT ... FROM gold.daily_city_kpis                 runs  1,930  credits     11.6
Fix: materialise the tile into a small gold table refreshed every 15 min ...: month credits 318 -> 72 (77% lower)
```
A new dashboard tile refreshed every minute with a full scan of a silver table.

## 2. The answer
- **Clarify:** which account, warehouse or project; when did it start; compute or storage?
- **Contain:** budget alerts and resource monitors; suspend or downsize the offending warehouse; cap the dashboard refresh.
- **Diagnose:** group the query history (Snowflake `QUERY_HISTORY`/`WAREHOUSE_METERING_HISTORY`, BigQuery `INFORMATION_SCHEMA.JOBS`, Databricks `system.billing.usage` + query history) by day, user, warehouse and normalised query text. Look for a step change and match it to deploys.
- **Fix:** materialise expensive repeated queries; incremental models instead of full rebuilds; right-size warehouses and auto-suspend; partition/cluster so filters prune; cache.
- **Prevent:** query tags per pipeline and dashboard; budgets per team; weekly top-10 cost review; cost check in code review for new dashboards.

## 3. Follow-ups
- *"Storage, not compute, doubled."* Time travel/fail-safe retention, forgotten clones/snapshots, unvacuumed Delta files, duplicated tables.
- *"Cut 30% without hurting anyone."* Ch 23 lesson 10 plus: auto-suspend 60 s, fewer refreshes, archive cold tables.

## Check yourself
1. Which three columns of the query history do you group by first?
2. Why does materialising the tile cut cost so much?
3. Name two storage causes of a cost spike.
