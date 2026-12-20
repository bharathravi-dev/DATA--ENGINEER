# 04: Data Arrived 2 Days Late

> Late data is normal: partners send files late, phones go offline, upstream jobs fail and catch up. The question is whether your tables can absorb it correctly and whether consumers know when numbers are final.

**Lab:** [project/labs/lab_03_late_data.py](project/labs/lab_03_late_data.py) · output [results/labs/lab_03_late_data.txt](project/results/labs/lab_03_late_data.txt)

---

## 1. The reproduction
The daily revenue table for 03-03 was published on 03-04 with 53,961 orders. On 03-05 a partner's file with 6,039 more orders for 03-03 lands.
1. Find the affected event dates from what arrived today: `WHERE ingest_date = '2026-03-05' AND order_date < '2026-03-05'` → `['2026-03-03']`.
2. Recompute **only** those partitions with `replaceWhere "order_date IN ('2026-03-03')"`.
3. Result: 03-03 goes from 53,961 to 60,000 orders; every other day is untouched; the gold commit's predicate shows exactly what was restated.

## 2. The answer
- **Clarify:** How late can data be (policy)? Have consumers already used the numbers (finance close)?
- **Contain:** nothing is broken yet; the risk is stale numbers. Flag the affected dates.
- **Diagnose:** which event dates did the late batch touch? (Track `ingest_date` next to `event_date` on every row.)
- **Fix:** restate the affected partitions idempotently (replaceWhere or MERGE), then downstream tables in dependency order.
- **Prevent / design:**
  - Partition by event date, process by ingest date (Ch 22 lesson 03).
  - A **lateness policy**: e.g. accept up to 7 days, days become final after 3; later data goes to a late table and a monthly restatement.
  - Publish per-partition `last_restated_at` so consumers can see changes.
  - Streaming: a watermark bounds lateness; events beyond it are dropped or routed to a side output; batch restates from the raw log (Ch 22 lesson 04, Ch 14).

## 3. Follow-ups
- *"Finance already closed March."* Don't change closed numbers silently: post adjustments in the next period, or reopen with sign-off. Agree that rule in advance.
- *"Late data every day for many days back?"* MERGE on keys instead of rewriting many partitions; or a nightly rebuild of the last N days.
- *"How do you even notice?"* Monitor the share of rows arriving late by lag bucket (Ch 20 freshness monitors).

## Check yourself
1. Which two dates does every row need, and why?
2. Write the query that finds partitions to restate.
3. What do you tell finance if their closed month changes?

---

**Next:** [05: Backfilling One Year of Historical Data](05-backfill-one-year.md)
