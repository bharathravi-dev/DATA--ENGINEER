# 15: Solutions

Checked solutions (✅) run in [project/solutions/solutions.py](project/solutions/solutions.py) in a few seconds; output in [results/solutions.txt](project/results/solutions.txt).

## 1. txnAppId / txnVersion
`df.write.format("delta").mode("append").option("txnAppId", "daily_orders").option("txnVersion", 20260305).save(path)`: Delta records the (appId, version) pair in the commit and skips a later write with the same or lower version for that appId, so retrying the job's append is a no-op. ⚠️ VERIFY option names for your Delta version.

## 2. ✅ Ledger
Data rows and the ledger row commit in one transaction; a second load of the same batch id finds it in the ledger and skips. Output: `loaded | skipped | loaded`, 150 rows.

## 3. Type change
`retyped = {c: (old, new)}` for columns present in both with different types; policy: hold, cast with validation into a new column, quarantine rows that fail to cast, agree with the producer.

## 4. Message to the producer
"Since 03-06 08:00 your orders feed sends `total_amount` instead of `amount` and no `coupon`. Our load is paused (no data lost). Please confirm: is `total_amount` a rename of `amount` with the same meaning (incl. taxes?), and is `coupon` gone for good? We need an answer by 14:00 to make the daily finance cut-off. Going forward, can we agree schema changes 1 week ahead via the contract?"

## 5. ✅ Affected partitions
Select event dates from today's ingest within the lateness window: `['2026-03-04', '2026-03-05']` for a 2-day policy; 03-02 goes to the late table.

## 6. last_restated_at
Add the column in the gold write (`current_timestamp()` for restated partitions only, via replaceWhere) and a view `SELECT order_date, revenue, last_restated_at FROM gold WHERE last_restated_at > current_date() - 1`.

## 7. Backfill estimate
If one month of 50M rows takes 6 minutes on 8 workers: 60 months × 6 = 6 hours sequential; with 3 parallel chunks ≈ 2 hours plus margin; cost = cluster $/hour × hours. Run one month first to measure, don't guess.

## 8. ✅ Planner
Sort months descending, drop done ones, slice into batches of 3: first batch `['2025-10', '2025-09', '2025-08']`.

## 9. Salting
Add `salt = rand() * 10` on the big side, explode the small side with salts 0–9, join on (key, salt). Rows per task for the hot key spread over 10 tasks; max/median drops from ~25× to a few ×.

## 10. Spark UI clicks
Jobs → slowest job → Stages: the stage with the longest duration → Summary metrics: max task duration and shuffle read ≫ median → sort tasks by duration → the top task's shuffle read; then SQL tab → the join node's row counts. Confirm the key with a `groupBy().count()`.

## 11. Top-10 per restaurant
`row_number() OVER (PARTITION BY restaurant_id ORDER BY order_time DESC)` and filter `<= 10`; for extreme skew, first take top-10 per (restaurant, salt) then top-10 of those.

## 12. Memory vs overhead
`executor.memory` is the JVM heap (execution + storage memory); `memoryOverhead` covers off-heap memory: Python worker processes running UDFs, Arrow buffers, native libraries. A pandas UDF with large batches can kill the container while the heap looks fine; raise overhead or lower `spark.sql.execution.arrow.maxRecordsPerBatch`.

## 13. ✅ Files per write
`ceil(rows × bytes_per_row / target)`: 50M × 60 B → 12; 2M × 60 B → 1; 1B × 125 B → 489.

## 14. Same file twice
Rows identical, `_metadata.file_path` differs, file sizes and row-hash sets identical. Prevent with file-level dedup (hash of content in the ingestion ledger) and Auto Loader's checkpoint.

## 15. Auto compaction
With `delta.autoOptimize.optimizeWrite = true` / `autoCompact = true` (Databricks; OSS Delta has `delta.autoCompact.enabled` in recent versions ⚠️ VERIFY), the micro-batch table ends with a handful of files instead of 60.

## 16. New prices
Lower spot discounts shrink the spot saving; the plan reorders by size within the same risk tiers, and may need right-sizing to reach 30%. The point: rerun the analysis with real prices.

## 17. ✅ Per-day reconciliation
Days off by more than 0.1%: 03-05 (+22.7%) and 03-07 (−22.5%); totals identical, so a total-only check misses it completely.

## 18. Delete detection
Weekly `source_keys EXCEPT target_keys` / anti-join removes ghosts; the 20 silent updates remain wrong until a full compare of row hashes or CDC.

## 19. Deployment plan
Add `revenue_v2` (expand), backfill history with the new rule, reconcile v1 vs v2 differences and explain them to finance, switch the dashboard view to v2, keep v1 for 30 days (rollback = view switch), then drop v1 (contract).

## 20–22
Use lesson 13's rubric for 20; lesson 01's five steps for 21. For 22, include: alert list with thresholds, first three checks for each (run log, freshness, row counts by layer), common fixes (rerun date, restate partitions), escalation contacts and the incident note template.

---

**Next:** [16: Interview Questions: the 12 Scenarios as 60-Second Answers](16-interview-questions.md)
