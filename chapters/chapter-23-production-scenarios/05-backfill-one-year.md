# 05: Backfilling One Year of Historical Data

> A new column, a fixed bug, a new table that needs history: backfills are routine and dangerous. They compete with daily jobs, run for hours or days, fail halfway, and can overwrite good data. The answer is a resumable, chunked, verified plan.

**Lab:** [project/labs/lab_04_backfill_one_year.py](project/labs/lab_04_backfill_one_year.py) · output [results/labs/lab_04_backfill_one_year.txt](project/results/labs/lab_04_backfill_one_year.txt)

---

## 1. The reproduction
`net_amount` must be computed for all of 2025 (730k orders here). A driver processes month by month, each with `replaceWhere "month = '2025-07'"`, and records each finished month in a control table.
- Run 1 fails in July (simulated preemption) after six months are done.
- Run 2 reads the control table and processes only July–December.
- Verification compares rows and totals per month with the source: 0 of 12 months mismatch.

## 2. The answer
- **Clarify:** why the backfill (bug fix vs new feature)? Read-only history or does it change published numbers? Deadline and budget?
- **Plan:**
  1. **Estimate** from one chunk: time and cost × number of chunks.
  2. **Chunk** by partition (day/month); each chunk idempotent (`replaceWhere`/MERGE) and retryable.
  3. **Track** progress in a control table; the driver skips finished chunks.
  4. **Order**: newest-first when recent data matters most; oldest-first when later chunks depend on earlier ones (cumulative metrics, SCD2).
  5. **Isolate**: separate cluster/queue, bounded parallelism, off-peak, so daily SLAs hold. Orchestrators help (Airflow backfill with `max_active_runs`; Ch 16).
  6. **Protect**: write to a new table/column, or keep time travel; verify before switching consumers.
- **Verify:** counts and sums per chunk vs source; spot-check the new logic on known rows.
- **Communicate:** announce restated history and the window.

## 3. Follow-ups
- *"The source system can't handle the extra reads."* Backfill from bronze/raw copies, not the OLTP source; throttle.
- *"Streaming job needs history too."* Backfill the table with batch, then start the stream from a checkpoint/offset after the backfill's end (or `startingTimestamp`).
- *"How long will it take?"* One month took X minutes on Y workers → 12 × X / parallelism, plus a margin. Show the arithmetic.

## Check yourself
1. Why chunk by partition, and what makes each chunk safe to retry?
2. When would you go oldest-first?
3. How do you keep the backfill from breaking the daily SLA?

---

**Next:** [06: A 20-Minute Job Now Takes 2 Hours](06-slow-job.md)
