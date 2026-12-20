# 11: Solutions

> Exercises 1–6 are in [project/solutions/solutions.py](project/solutions/solutions.py). Run `python solutions/solutions.py`. Real output:

```text
Exercise 1: rider_on_time matches on 80 riders; worst rider 9 at 56.9% on time
Exercise 2: all 4 mistakes fixed; the T-SQL now MATCHes on silver and both gold tables
Exercise 3: 200 GB JSON scanned in full $22,000/month -> one dt partition $60 -> plus Parquet + column pruning $4.52
Exercise 4: analyst policy: 5 statements, 0 lint findings, no access to raw/ or silver/
Exercise 5: TARGET_LAG daily $3.00, hourly $72.00, 1 minute $2,160.00 a month (the minimum billing and auto-suspend dominate, not the 10 s of work)
Exercise 6: 3 prefixes for 3 days; 1,811 events landed in a later dt= folder, which is why gold groups by placed date
6/6 solutions passed
```

## Exercise 1
BigQuery version:

```sql
SELECT rider_id, COUNT(*) AS deliveries,
       ROUND(AVG(IF(TIMESTAMP_DIFF(delivered_ts, placed_ts, SECOND) <= 45 * 60, 1.0, 0.0)), 3) AS on_time_rate
FROM foodrun_silver.orders WHERE status = 'delivered' GROUP BY rider_id
```

The reference uses DuckDB's `epoch(delivered_ts - placed_ts)`. Writing the logic once in a reference and checking each dialect against it is the whole idea of `check_sql.py`. Rider 9 delivered only 56.9% within 45 minutes. The generator assigns riders at random, so differences between riders here are mostly chance plus how many Bengaluru orders (6 minutes slower) each one got. In a real system, check volume and city mix before blaming a rider.

## Exercise 2
| Bug | Fix | How it shows in a dashboard |
|---|---|---|
| `ORDER BY dt DESC` for the latest event | `ORDER BY event_ts DESC, event_id DESC` | 1,142 orders show a stale status; delivered counts drop for no reason |
| `DATEDIFF(...) / 60` (integer division) | `/ 60.0` | average delivery minutes always end in .00-ish and are lower than reality |
| revenue `SUM(s.amount)` over all statuses | `SUM(CASE WHEN status = 'delivered' THEN amount END)` | revenue includes cancelled and in-flight orders: too high by about 10% |
| `RANK()` without a tie-breaker, plus `amount > 1000` in WHERE | `ROW_NUMBER()` with `restaurant_id` as tie-breaker; drop the filter | the "top 3" are the top 3 among big orders only, and ties can return 4 rows |

The solution writes the fixed file to `results/ex2_fixed_tsql.sql` and checks it.

## Exercise 3
`queries = 50 × 20 × 22 = 22,000` a month.
- (a) 22,000 × 200 GB = 4,400 TB × $5 = **$22,000**.
- (b) one day of 365: 0.55 GB per query → **$60**.
- (c) Parquet (÷4) and 3 of 10 columns (×0.3): 0.041 GB per query → **$4.52**.

Same data, same questions, about 4,900 times cheaper. That is why partitioning and columnar formats come before any "should we buy a warehouse" discussion.

## Exercise 4
Five statements: query in the lab workgroup only; read the catalog, the `foodrun_gold` database and its tables; `s3:GetObject` on `gold/*`; get and put on `athena-results/*`; `ListBucket` and `GetBucketLocation` on the bucket. No wildcards in actions, no `Resource: "*"`. Note that `s3:ListBucket` on the bucket lets the analyst *list* `raw/` keys. To stop even that, add a `Condition` with `s3:prefix` limited to `gold/` and `athena-results/`.

## Exercise 5
Each refresh bills `max(60, run) + 60` seconds (minimum plus auto-suspend idle), unless the next refresh arrives before the warehouse suspends. Then it never suspends.
- 1 day: 1 × 120 s × 30 days = 1 hour → 1 credit → **$3**.
- 1 hour: 24 × 120 s = 48 min/day → 24 credits/month → **$72**.
- 1 minute: the gap (60 s) is shorter than run + auto-suspend (about 71 s), so the warehouse runs 24 hours a day → 720 credits → **$2,160**.

The work itself is about 11 seconds per refresh. The billing rules, not the query, decide the cost.

## Exercise 6
(a) One prefix per day: `s3://<bucket>/raw/order_events/dt=2026-12-03/`, `...04/`, `...05/`. (b) `sqlglot.transpile(sql, read="athena", write=d)` keeps `BETWEEN '2026-12-03' AND '2026-12-05'` for all three. Pruning still depends on each platform's table definition (projection, hive partitioning, Auto Loader paths). (c) 1,811 events. If gold grouped by `dt`, those orders would count on the wrong day.

## Exercises 7–10 (real accounts)
Graded by evidence. What a good answer contains:
- **7:** all seven evidence items; Glue billed duration (at least 1 minute); the day's cost by service.
- **8:** the error names `s3:GetObject` and the `code/` key; it is in the Glue job run's error message and CloudWatch log `/aws-glue/jobs/error`; the fix adds the one resource back; the story ends with "and I added the IAM linter to CI".
- **9:** the event log's `flow_progress` entry for `silver_orders` shows `dropped_records: 1` for `valid_status`.
- **10:** a table of estimate vs actual per service, with reasons (minimum units, retries, a forgotten schedule, region price differences).

---

**Next:** [12: Interview Questions](12-interview-questions.md)
