# 05: BigQuery Performance and Cost

> On-demand BigQuery bills the **bytes a query reads**. Read fewer columns, fewer partitions and fewer blocks, and queries get both cheaper and faster. With editions you pay for slot time instead, so the same habits still cut the bill.

**Code:** [project/labs/lab_04_bq_cost.py](project/labs/lab_04_bq_cost.py) · **Output:** [results/lab_04_bq_cost.txt](project/results/lab_04_bq_cost.txt)

---

## 1. Bytes billed, measured
Lab 04 builds a 3,000,000-row orders table (365 daily partitions, clustered by city) and prices queries with BigQuery's rules: INT64, FLOAT64, DATE and TIMESTAMP are 8 bytes; STRING is 2 + its UTF-8 length.
```
query                                                        bytes billed  at 30B rows
SELECT * FROM orders                                          429,209,128       $24.40
SELECT * FROM orders LIMIT 10                                 429,209,128       $24.40
SELECT city, SUM(amount) FROM orders GROUP BY city             51,753,945        $2.94
... WHERE order_date >= '2026-12-25'  (partition filter)        1,452,871        $0.08
... and city = 'Pune'  (cluster filter)                           498,029        $0.03
```
- **`LIMIT` doesn't reduce bytes.** The columns are still read. Use the table preview (free) to look at data.
- **Name columns.** Two columns instead of nine: 8.3× less. The `notes` STRING column alone is most of `SELECT *`.
- **Filter on the partition column**, directly. 7 of 365 days: another 36×. A filter wrapped in a function (`WHERE FORMAT_DATE('%Y', order_date) = '2026'`) or coming from a subquery may not prune; the dry run tells you.
- **Clustering** cut another 2.9×. The dry-run estimate doesn't include cluster pruning, so the bill can come in lower than the estimate.
- On-demand queries are billed at least 10 MB per table referenced.

## 2. On-demand or editions?
```
on-demand vs a 100-slot Enterprise baseline reservation, per month (730 h):
  reservation $4,380/month = on-demand price of 701 TiB scanned
     50 TiB/month scanned: on-demand $      306  -> on-demand
   1500 TiB/month scanned: on-demand $    9,369  -> reservation
```
Most teams start on-demand. Move a workload to editions when its scanned TiB gets close to the break-even, when you need a predictable bill, or when one team's heavy jobs must not slow another's (separate reservations). Editions autoscale above the baseline per slot-second, and you can mix: reservations for ETL, on-demand for ad hoc.

## 3. Performance checklist
| Do | Why |
|---|---|
| Filter early, aggregate before joins | Less data through shuffle |
| Put the largest table first in a join; filter the others | Broadcast joins for small tables |
| Avoid `ORDER BY` without `LIMIT` on big results | One worker sorts everything |
| Use `APPROX_COUNT_DISTINCT` for dashboards | Exact distinct is expensive at scale |
| Nest child records (lesson 04) | No join at query time |
| Materialized views for repeated aggregates | Incrementally maintained, and the optimizer rewrites matching queries to use them |
| BI Engine for dashboards | In-memory, sub-second |
| Search indexes for needle-in-haystack lookups on logs | `SEARCH()` skips blocks |
| Read the **execution graph** (query plan) | Stages, slot time, bytes shuffled, skew (one worker much slower) |

## 4. Cost controls
| Control | Where |
|---|---|
| Custom quotas: max bytes per user or project per day | IAM & Admin > Quotas |
| `maximum_bytes_billed` on a query or in the client | Query fails instead of costing more |
| `require_partition_filter = TRUE` | Refuses unfiltered scans |
| Dry runs in CI for dbt/Dataform models | Catch a full-scan model before it merges |
| `INFORMATION_SCHEMA.JOBS` and the billing export to BigQuery | Who spent what (queries in [bigquery.sql](project/gcp_real/bigquery.sql)) |
| Partition expiration, table expiration on scratch datasets | Storage you forgot about |
| Budgets and alerts in Cloud Billing | Email or Pub/Sub at 50/90/100% |

## Check yourself
1. Why doesn't `LIMIT 10` make `SELECT *` cheaper?
2. Your dry run says 2 TB but the bill says 400 GB. Why can that happen?
3. At what point would you move a team from on-demand to an editions reservation?

---

**Next:** [06: Getting Data into BigQuery](06-loading-and-streaming-into-bigquery.md)
