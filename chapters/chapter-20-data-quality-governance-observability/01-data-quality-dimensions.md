# 01: Data Quality Dimensions

> "Is the data good?" is too vague to fix. Quality dimensions split it into questions you can measure: is it complete, valid, consistent, unique, on time? This lesson measures all of them on a week of FoodRun orders with plain SQL and finds the problems hidden in the sample data.

## What you'll learn
- The dimensions: completeness, accuracy (validity), consistency, timeliness, uniqueness
- Turning each into a SQL metric and a threshold
- Reconciliation against the source
- What row-level checks can't see

**Lab:** [project/labs/lab_01_quality_dimensions.py](project/labs/lab_01_quality_dimensions.py) · output [results/labs/lab_01_quality_dimensions.txt](project/results/labs/lab_01_quality_dimensions.txt)

---

## 1. The chapter's data
[common.py](project/common.py) generates 35 days of FoodRun orders (2026-02-01 to 2026-03-07), 2,000 customers with PII and 120 restaurants, deterministically (seed 20). It injects the problems real pipelines see:
| Problem | Where | Dimension |
|---|---|---|
| `city` missing on ~0.4% of rows | every day | completeness |
| a bad deploy writes negative amounts | 2026-03-03 (111 rows) | accuracy / validity |
| a retried load duplicates rows | 2026-03-04 (150 rows) | uniqueness |
| orders reference unknown customers; delivered before ordered | ~0.2–0.3% every day | consistency |
| an upstream outage loses ~60% of orders | 2026-03-06 | volume (completeness of the *dataset*) |
| the file lands at 09:40 instead of ~02:30 | 2026-03-07 | timeliness |

## 2. The dimensions
| Dimension | Question | FoodRun metric |
|---|---|---|
| **Completeness** | Are required values and records present? | `% rows with city`, rows vs the source's control total |
| **Accuracy** | Does the data match reality? | Needs a source of truth; in practice measured through **validity** (`amount > 0`, `status` in the allowed set) and reconciliation |
| **Consistency** | Does it agree with itself and other data? | customer exists in `customers`; `delivered_at >= ordered_at` |
| **Timeliness** | Is it available when needed? | landed by 06:00 the next morning |
| **Uniqueness** | One record per real-world thing? | `count(DISTINCT order_id) / count(*)` |
Other lists add **validity** as its own dimension (format, range, set membership) and **integrity** (relationships). The names vary between frameworks (DAMA, ISO 8000); the habit of measuring each separately is what matters.

## 3. One query, five dimensions
```sql
SELECT order_date,
       avg((o.city IS NOT NULL)::INT)                                                      AS completeness,
       avg((o.amount > 0 AND o.status IN ('delivered','cancelled','refunded'))::INT)       AS validity,
       avg((c.customer_id IS NOT NULL AND (delivered_at IS NULL OR delivered_at >= ordered_at))::INT) AS consistency,
       count(DISTINCT order_id) / count(*)                                                 AS uniqueness
FROM orders o LEFT JOIN customers c USING (customer_id)
GROUP BY order_date
```
plus timeliness from the arrival log. Lab output:
```
order_date  rows  complete%  valid%  consistent%  unique% landed timeliness
2026-03-01  1496      99.67  100.00        99.53    100.0  02:23    on time
2026-03-03  1170      99.32   90.51        99.23    100.0  02:37    on time
2026-03-04  1327      99.77  100.00        99.40     88.7  02:25    on time
2026-03-06   490     100.00  100.00        98.98    100.0  02:32    on time
2026-03-07  1435      99.65  100.00        99.51    100.0  09:40       LATE
```
With thresholds (complete ≥ 99%, valid ≥ 99.5%, consistent ≥ 99%, unique = 100%):
```
2026-03-03  FAIL  valid%=90.51
2026-03-04  FAIL  unique%=88.7
2026-03-06  FAIL  consistent%=98.98
2026-03-07  FAIL  timeliness=landed 09:40
```
2026-03-06 "fails" consistency because 5 of 490 rows are bad, the normal rate on a small day. **Percentages on small batches are noisy.** Combine a rate with a minimum count, or use warn and fail levels (lesson 03).

## 4. Reconcile with the source
Row-level checks can't tell you rows are *missing*. Ask the source for a **control total** (row count, sum of amounts, max id) per batch and compare:
```
2026-03-06  source   490  lake   490  match
```
Every file arrived whole. So 2026-03-06's drop to 490 orders happened *upstream*: the source itself was short. No check on these 490 rows can see that. Only comparing the volume with history (lesson 10) catches it. That's why mature teams combine three layers:
1. **Rules** on rows and batches (this lesson, lessons 02–04).
2. **Reconciliation** with the source and between layers (bronze count = silver + quarantine).
3. **Monitors** on trends: volume, freshness, distributions (lesson 10).

## 5. Where checks run
- **On ingest (bronze → silver):** schema, required fields, ranges, duplicates. Bad rows go to quarantine (lesson 04).
- **Before publishing (silver → gold):** business rules, reconciliation, volume. A failure stops publication (circuit breaker), so dashboards keep yesterday's correct numbers instead of today's wrong ones.
- **In CI:** run the checks on sample data when the pipeline code changes (Ch 19).
- **Continuously:** monitors on the published tables.

Cost note: a full-table check every run gets expensive on big tables. Check the new partition, sample, or use metadata (row counts and min/max from Delta/Iceberg statistics).

## 6. Interview answer
> "I break quality into dimensions I can measure: completeness (null rates, row counts against source control totals), validity as the measurable part of accuracy, consistency across tables, timeliness against an SLA, and uniqueness of keys. Each becomes a metric with a threshold and a severity. Row-level rules catch bad rows, reconciliation catches lost rows, and trend monitors catch things like an upstream outage that leaves a perfectly valid but half-empty file. In the FoodRun data, the volume drop passed every row check and was only caught by comparing with the same weekday."

---

**Next:** [02: Great Expectations](02-great-expectations.md)
