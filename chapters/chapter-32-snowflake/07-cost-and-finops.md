# 07: Cost and FinOps

> Snowflake bills compute per second, and compute is usually 80%+ of the bill. Most savings come from three settings and one habit: auto-suspend, right size, separate warehouses, and looking at what actually runs.

**Code:** [project/labs/lab_07_cost.py](project/labs/lab_07_cost.py) · real SQL: [project/snowflake_sql/07_cost.sql](project/snowflake_sql/07_cost.sql)

---

## 1. The billing rules
| Item | Rule |
|---|---|
| Warehouse credits/hour | XS 1, S 2, M 4, L 8, XL 16, 2XL 32 … (doubles each size) |
| Billing | Per second while running, **60-second minimum** each time it resumes |
| Idle | A running warehouse bills until `AUTO_SUSPEND` seconds of no queries |
| Multi-cluster | Each extra running cluster bills the same rate |
| Cloud services | Free up to 10% of daily warehouse credits |
| Serverless (Snowpipe, tasks, clustering, search opt., dynamic tables, MV) | Billed separately, per feature |
| Storage | Per TB/month compressed; time travel and fail-safe bytes count |
| Credit price | Depends on edition, cloud, region and contract (on-demand roughly $2–4) |

## 2. The simulation
300 dashboard queries in two bursts, each 40 s on XS, $3/credit:
```
size   suspend  query s  resumes  billed min  credits  USD/day
XS         600     40.0        3       293.8      4.9    14.69
XS          60     40.0       18       229.3     3.82    11.46
S           60     20.0       47       177.7     5.92    17.77
M           60     10.0       56       166.6    11.11    33.33
XL          60      2.5       70       158.5    42.26   126.79
```
And one nightly job that takes 2 hours on XS:
```
  XS  runs  120.0 min,  2.02 credits
  M   runs   30.0 min,  2.07 credits
  XL  runs    7.5 min,  2.27 credits
```
**Lessons:**
- For **big scan-heavy jobs**, a bigger warehouse finishes proportionally faster for about the same credits. Size up for speed; it's nearly free (until the query stops scaling).
- For **many short queries**, a bigger warehouse can't make each query much faster but idles at a higher rate: cost goes up linearly.
- **Auto-suspend 60 s** saved 22% here. BI warehouses sometimes keep 5–10 minutes so the disk cache stays warm; measure.

## 3. A FinOps checklist
1. One warehouse per workload (load, transform, BI, data science) with its own resource monitor.
2. `AUTO_SUSPEND = 60` for batch, `STATEMENT_TIMEOUT_IN_SECONDS` everywhere (stop runaway queries).
3. Resource monitors: notify at 75%, suspend at 100%.
4. Weekly: top warehouses (`WAREHOUSE_METERING_HISTORY`), top queries (`QUERY_ATTRIBUTION_HISTORY`), serverless features (`METERING_HISTORY`), table storage including time travel.
5. Transient tables for staging (no fail-safe storage); shorter retention for big, rebuildable tables.
6. Tag warehouses/queries by team (`QUERY_TAG`, object tags) for chargeback.
7. Fix the expensive queries: pruning, spills, repeated full refreshes → incremental (dynamic tables / dbt incremental).

## Check yourself
1. Why is an XL warehouse about as cheap as an XS for a 2-hour scan, but 11× more for the dashboards?
2. What's the minimum charge for a 5-second query on a suspended warehouse?
3. Name three places storage cost hides.

---

**Next:** [08: Security, RBAC and Governance](08-security-rbac-governance.md)
