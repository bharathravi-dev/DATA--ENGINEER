# 07: Incremental API Loads: Watermark, Overlap Window, Idempotent MERGE

> Pulling everything every day works until the API has 50 million rows or charges per call. An **incremental load** asks only for what changed since last time. Done naively it silently loses data. This lesson compares three strategies on simulated days and shows the one that's both cheap and correct.

## What you'll learn
- Watermarks (high-water marks) on a "last updated" column, stored as state
- Why "watermark only" misses late-arriving rows, and how an overlap window fixes it
- MERGE that only applies newer versions, so overlaps and re-runs are harmless
- When to save state (after the writes, atomically)

**Lab:** [project/labs/lab_07_incremental_api.py](project/labs/lab_07_incremental_api.py) · output in [results/labs/lab_07_incremental_api.txt](project/results/labs/lab_07_incremental_api.txt) · code: `ingest_ratings`, `merge_latest`, `save_state` in [project/pipeline/foodrun_integrations.py](project/pipeline/foodrun_integrations.py)

---

## 1. Three strategies, four days
Day 2: 300 ratings change and 50 restaurants are added. Day 3: 100 change. Before day 4: an update to restaurant 7 lands on the partner's side **stamped 2 minutes before** the newest row we already loaded (clock skew, a replica that caught up late, a delayed batch on their side), then 100 more change.
```
== A_full_refresh ==
    day 1: fetched 2500 (13 req) ins 2500 upd   0
    day 2: fetched 2550 (13 req) ins   50 upd 300
    day 3: fetched 2550 (13 req) ins    0 upd 100
    day 4: fetched 2550 (13 req) ins    0 upd 101
    silver rows 2550 | restaurant 7 rating in lake 1.0 vs partner 1.0 -> OK
== B_watermark_only ==
    day 1: fetched 2500 (13 req) ins 2500 upd   0
    day 2: fetched  350 ( 2 req) ins   50 upd 300
    day 3: fetched  100 ( 1 req) ins    0 upd 100
    day 4: fetched  100 ( 1 req) ins    0 upd 100
    silver rows 2550 | restaurant 7 rating in lake 4.1 vs partner 1.0 -> MISSED the late update
== C_watermark_overlap_10min ==
    day 1: fetched 2500 (13 req) ins 2500 upd   0
    day 2: fetched  880 ( 5 req) ins   50 upd 300
    day 3: fetched  440 ( 3 req) ins    0 upd 100
    day 4: fetched  196 ( 1 req) ins    0 upd 101
    silver rows 2550 | restaurant 7 rating in lake 1.0 vs partner 1.0 -> OK
```
- **A. Full refresh**: always correct, cost grows with the table, not with the change. Fine for small reference data.
- **B. Watermark only**: `updated_since = max(updated_at) loaded so far`. Cheapest, but anything that shows up later **with an older timestamp** is never fetched. No error, no alert: the lake is just wrong forever (4.1 vs 1.0).
- **C. Watermark + overlap**: ask from `watermark − 10 minutes`. A little re-reading (880 instead of 350 rows on day 2), and the MERGE drops what's already there. Catches anything up to 10 minutes late.

How big an overlap? Bigger than the worst lateness you expect (measure it: compare `_ingested_at` with `updated_at` over time). Minutes for well-behaved APIs; hours or a day for sources with batchy back-ends. Add a periodic **full reconciliation** (weekly full pull, compare counts/checksums) to catch anything older.

## 2. The MERGE that makes overlaps safe
```python
w = Window.partitionBy(key).orderBy(F.col(order_col).desc())
latest = df.withColumn("_rn", F.row_number().over(w)).filter("_rn = 1").drop("_rn")   # 1. newest per key in the batch
(DeltaTable.forPath(spark, path).alias("t")
   .merge(latest.alias("s"), f"t.{key} = s.{key}")
   .whenMatchedUpdateAll(condition=f"s.{order_col} > t.{order_col}")                  # 2. only if newer
   .whenNotMatchedInsertAll()
   .execute())
```
1. **Dedupe the batch first.** If one batch has two versions of a key, Delta MERGE fails ("multiple source rows matched", Ch 1 L12 / Ch 7). Keep the newest.
2. **Only update when newer.** Re-reading old versions (overlap, replays, a backfill) can never overwrite newer data.

With these two rules a run is **idempotent**:
```
re-run 1: fetched 600 -> inserted 0, updated 0
re-run 2: fetched 600 -> inserted 0, updated 0
silver rows still 2500
```

## 3. Where state lives and when it's saved
```python
state = load_state("state.json")          # {"ratings_watermark": "2026-03-01T06:41:40Z", ...}
r = ingest_ratings(..., state)             # updates state in memory
o = ingest_orders(..., state)
build_gold(...)
save_state("state.json", state)            # only after every write succeeded; write tmp file + rename (atomic)
```
- Save the watermark **after** the data is committed. Save it before, and a crash loses that window of data forever. Save it after, and a crash means the window is re-read, which the idempotent MERGE absorbs.
- Use the **max timestamp actually received**, not "now". "Now" skips anything with a timestamp between the last row and the clock (and clocks differ between systems).
- Where to keep state in production: a small Delta control table (`etl_watermarks(source, watermark, run_id, updated_at)`), the orchestrator's variables, Glue job bookmarks, or derive it from the target (`SELECT max(updated_at) FROM silver`) which can never drift from the data.
- Never use `>=` without dedupe, or `>` without an overlap, on timestamps with second precision: rows sharing the boundary second get duplicated or lost.

## 4. Deletes
An `updated_since` feed never tells you about **deleted** rows. Options: the API offers a deletions endpoint or soft-delete flag (`is_deleted`, `deleted_at`), periodic full snapshot compared with the lake (anti-join → mark deleted), or CDC from the source database (Ch 14).

## Try it
1. Change the late update to `seconds_back=900` (15 minutes). Which strategies catch it now? What overlap would you need?
2. Store the watermark in a Delta table instead of `state.json`. What does a re-run read?
3. Make strategy B safe without an overlap by deriving the watermark from `max(updated_at)` in silver. Does that fix late data? (Answer in the solutions.)

## Key takeaways
- Watermark-only incremental loads silently drop late-arriving rows.
- Re-read an overlap window and MERGE "newest wins" with in-batch dedupe: cheap, correct, re-runnable.
- Commit data first, then the watermark; use the max timestamp received; reconcile periodically; handle deletes explicitly.

Next: [08: JDBC parallel reads](08-jdbc-parallel-reads.md)
