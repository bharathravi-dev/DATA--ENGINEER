# 09: Backfills and Idempotent Tasks ⭐⭐

> "Reload March" is a normal request: a bug fix, a new column, a late upstream file. If tasks aren't idempotent, a backfill doubles the data. This lab backfills five days twice into two tables, one append-only and one partition-overwrite, and counts rows.

## What you'll learn
- What idempotent means for a task, and the patterns that achieve it
- Backfills in Airflow 3: `airflow backfill create`, REST API, UI; `reprocess_behavior`
- Clearing tasks/runs, and the logical date as the partition key

**DAGs:** [project/dags/l09_backfill_idempotency.py](project/dags/l09_backfill_idempotency.py) · **Lab:** [project/labs/lab_09_backfill_idempotency.py](project/labs/lab_09_backfill_idempotency.py) · output [results/labs/lab_09_backfill_idempotency.txt](project/results/labs/lab_09_backfill_idempotency.txt)

---

## 1. Lab: two backfills of 2026-03-01..03-05
```
l09_append: backfill 1 (reprocess_behavior=none), backfill 2 (reprocess_behavior=completed)
    backfill__2026-03-01 loaded 2026-03-01: table now has 300 rows for that day
    ...
    backfill__2026-03-01 loaded 2026-03-01: table now has 600 rows for that day      <- duplicated
    l09_append: 3000 rows in the table for 5 days x 300 orders (expected 1500)

l09_partition: same two backfills
    ... 300 rows for that day (both times)
    l09_partition: 1500 rows in the table for 5 days x 300 orders (expected 1500)
run types: ['backfill']
```
```python
def load_partition(day, rows):          # idempotent
    con.execute("BEGIN")
    con.execute("DELETE FROM orders WHERE order_date = ?", [day])
    con.executemany("INSERT INTO orders VALUES (...)", rows)
    con.execute("COMMIT")
```

## 2. Idempotency patterns
| Pattern | Example |
|---|---|
| **Overwrite a partition** keyed by the logical date | `DELETE WHERE date = ds` + `INSERT` in one transaction; `INSERT OVERWRITE ... PARTITION (dt='{{ ds }}')`; Delta `replaceWhere` (Ch 7) |
| **MERGE on a natural key** | Upserts (Ch 7, Ch 14 lesson 09) |
| **Deterministic output paths** | `s3://lake/orders/dt={{ ds }}/` written fresh, not appended |
| **Dedupe on read** | Event id + `QUALIFY ROW_NUMBER() = 1` (Ch 1) |
| **Guard side effects** | Record "email sent for order X" before/with sending |

And **derive the partition from the logical date**, never `today()`: a backfill for March then writes March.

## 3. Backfills in Airflow 3
```bash
airflow backfill create --dag-id l09_partition --from-date 2026-03-01 --to-date 2026-03-05 \
    --reprocess-behavior completed --max-active-runs 2
```
or `POST /api/v2/backfills` (what the lab does), or the UI's "Backfill" button. Backfill runs are **created and run by the scheduler** (run type `backfill`), unlike Airflow 2's `airflow dags backfill` which ran in your terminal.
- `reprocess_behavior`: `none` (only missing days), `failed` (missing + failed), `completed` (everything again).
- In the lab, backfill runs stayed **queued while the DAG was paused** and started once it was unpaused (Airflow 3.4.1). The lab DAGs set `end_date` so unpausing doesn't also schedule "today".
- Only one active backfill per DAG; `max_active_runs` limits parallel days.
- **Clear** = re-run existing runs/tasks: UI, `airflow tasks clear`, or `POST /dags/{id}/clearTaskInstances` (mini project step 4).

## 4. Backfill checklist
1. Is every task idempotent for a given logical date?
2. Will the backfill overload sources or the warehouse? Set `max_active_runs`, pools.
3. Does downstream (asset consumers, reports) need to re-run too?
4. Run one day first, compare with the expected result, then the range.

## 5. Interview answer
> "An idempotent task gives the same result however many times it runs for the same logical date. I overwrite the partition for that date in a transaction, or MERGE on a key, and never use now() to decide what to load. Then backfills and retries are safe: in Airflow 3 I create a backfill for the date range with reprocess behaviour, limited by max_active_runs."

---

**Next:** [10: Executors: Local, Celery, Kubernetes (and Concurrency Controls)](10-executors.md)
