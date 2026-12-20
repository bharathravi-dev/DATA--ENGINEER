# 15: Mini Project: An Incremental FoodRun Delta Lakehouse ⭐⭐

> Chapter 6's project loaded **orders**. Real apps send **events**: an order is PLACED, then goes OUT_FOR_DELIVERY, then is DELIVERED, sometimes a day later, and sometimes REFUNDED the day after that. Events arrive twice. A job has a bug. This project builds a Delta lakehouse that handles all of it: bronze that loads each file once, silver that keeps each order's latest status with a guarded `MERGE`, gold that uses **Change Data Feed** to rebuild only the dates that changed, a planted bug undone with `RESTORE`, and maintenance at the end. Everything runs on your laptop and the numbers below are real.

## What you'll build
- **Bronze:** append each new landing file exactly once (`_source_file` makes it idempotent)
- **Silver:** dedupe events, keep the latest event per order, `MERGE` only newer events, CDF on
- **Gold:** daily revenue per city, updated **only for dates whose orders changed**, swapped in with `replaceWhere`
- **Incident drill:** a buggy `UPDATE` multiplies a day's revenue by 100; find it in `DESCRIBE HISTORY`, `RESTORE`, and let gold heal itself
- **Maintenance:** `OPTIMIZE`, `ZORDER`, `VACUUM DRY RUN`

**You need:** Python 3.9+, `pip install -r project/requirements.txt`, Java 17 or 21. Run: `cd project && ./run_local.sh` (about 2 minutes). Output is saved to [results/run_output.txt](project/results/run_output.txt).

---

## 1. The project folder

```
project/
├── common.py                 fake FoodRun orders (same restaurants as Ch 6), a Delta SparkSession
├── requirements.txt
├── run_labs.sh               runs every lab → results/labs/
├── run_local.sh              runs this mini project → results/run_output.txt
├── labs/                     lab_01 … lab_14, one per lesson
└── pipeline/
    ├── generate_events.py    drops one day of order EVENTS into data/landing/
    ├── lakelib.py            paths, schema, the gold update logic (shared)
    ├── 01_bronze.py          new landing files → bronze_events (append once)
    ├── 02_silver_merge.py    bronze → silver_orders (dedupe, latest event, guarded MERGE)
    ├── 03_gold_cdf.py        silver's change feed → gold_daily_city (changed dates only)
    ├── 04_bad_write_and_restore.py   the incident drill
    └── 05_maintenance.py     OPTIMIZE, ZORDER, VACUUM DRY RUN
```

```
 data/landing/events_*.json       bronze_events              silver_orders (CDF on)         gold_daily_city
┌──────────────────────────┐   ┌──────────────────┐   ┌──────────────────────────┐   ┌──────────────────────┐
│ 1 file per day           │──►│ every event line │──►│ 1 row per order, latest  │──►│ order_date × city:   │
│ PLACED/DELIVERED/...     │   │ + _source_file   │   │ status, MERGE only if    │   │ orders, delivered,   │
│ late events, refunds,    │   │ + _ingested_at   │   │ event is newer           │   │ refunded, revenue    │
│ 1% duplicates            │   │ append once      │   │                          │   │ rebuilt per changed  │
└──────────────────────────┘   └──────────────────┘   └──────────┬───────────────┘   │ date (replaceWhere)  │
                                                                  │ table_changes     └──────────────────────┘
                                                                  └──────────────────────────► ▲
```

### The planted problems

| Problem | How the generator makes it | Who handles it |
|---|---|---|
| Duplicate events | ~1% of events sent twice with the same `event_id` | Silver: `dropDuplicates(["event_id"])` |
| Several events per order | PLACED then a final status | Silver: `row_number()` over `event_ts DESC` |
| Late events | Orders still OUT_FOR_DELIVERY at day end get DELIVERED in the **next** day's file | Silver `MERGE` updates the old order; gold rebuilds **yesterday** too |
| Refunds | ~2% of yesterday's delivered orders get a REFUNDED event today | Same as late events |
| Re-runs | `run_local.sh` runs everything twice with no new data | Bronze skips loaded files; the `MERGE` guard does nothing; gold sees no changes |
| A buggy job | `UPDATE ... total_amount * 100` | `DESCRIBE HISTORY`, `RESTORE`, CDF |

---

## 2. Bronze: load each file once

[01_bronze.py](project/pipeline/01_bronze.py) lists the landing files, asks bronze which `_source_file` values it already has, and appends only the new ones. This is the "remember what you loaded" job that Auto Loader's checkpoint does for you on Databricks (Ch 6 lesson 08).

```
== Step 1: day 1 lands, then bronze -> silver -> gold ==
    landed events_2026-03-01.json: 2020 events (1000 new orders, 0 late DELIVERED for yesterday, 0 refunds, 20 duplicates)
    landing files: 1, already in bronze: 0, new: 1
    events_2026-03-01.json -> bronze v0 WRITE (numOutputRows=2020)
    bronze now has 2020 rows
```

1,000 orders × 2 events (PLACED + final) = 2,000, plus 20 duplicates = 2,020 lines. Bronze keeps all of them, duplicates included. That's bronze's job.

---

## 3. Silver: dedupe, latest event, guarded MERGE

[02_silver_merge.py](project/pipeline/02_silver_merge.py):

```python
events = bronze.dropDuplicates(["event_id"])
latest = (events
    .withColumn("rn", F.row_number().over(Window.partitionBy("order_id").orderBy(F.col("event_ts").desc())))
    .filter("rn = 1") ...)

(DeltaTable.forPath(spark, SILVER).alias("t")
    .merge(latest.alias("s"), "t.order_id = s.order_id")
    .whenMatchedUpdateAll(condition="s.last_event_ts > t.last_event_ts")   # only move forward
    .whenNotMatchedInsertAll()
    .execute())
```

Silver is created once with `TBLPROPERTIES (delta.enableChangeDataFeed = true)` so gold can ask what changed.

```
    created silver with delta.enableChangeDataFeed = true
    bronze events: 2020, after dropping duplicate event_ids: 2000
    orders (latest event each): 1000
    silver v1 MERGE: numTargetRowsInserted=1000, numTargetRowsUpdated=0, numTargetRowsCopied=0
    silver by status: {'CANCELLED': 87, 'DELIVERED': 874, 'OUT_FOR_DELIVERY': 39}
```

**Design note:** this silver re-reads all of bronze every run, which is simple and fine at this size. At scale you'd read only new bronze rows (bronze's own CDF, or a streaming read with `availableNow`, Ch 14), and the guard keeps it correct either way.

---

## 4. Gold: rebuild only what changed

[lakelib.update_gold()](project/pipeline/lakelib.py) remembers the last silver version it processed in `lake/_state/`. Each run:

1. Reads silver's change feed from `last + 1` to now.
2. Collects the distinct `order_date`s in those changes.
3. Recomputes gold for just those dates from current silver.
4. Writes them with `mode("overwrite").option("replaceWhere", "order_date IN (...)")`: one atomic commit that replaces only those dates.

```
    first run: built gold from all of silver (silver v1)
    order_date    orders  delivered  refunded    revenue
    2026-03-01      1000        874         0     385870
```

---

## 5. Re-run with no new data

```
== Step 2: run everything AGAIN with no new data (expect nothing to change) ==
    landing files: 1, already in bronze: 1, new: 0
    bronze now has 2020 rows
    silver v2 MERGE: numTargetRowsInserted=0, numTargetRowsUpdated=0, numTargetRowsCopied=1000
    silver v2 -> v2 changes: {}
    no rows changed: gold untouched
```

Every layer is **idempotent**. One detail worth noticing: the silver `MERGE` still made a commit (v2) and **copied 1,000 rows**, because all 1,000 orders matched the join and their file was rewritten even though the guard stopped every update. The data didn't change, and the change feed for v2 is empty, so gold did nothing. A cheaper silver would skip the `MERGE` when there are no new bronze rows. That's exercise D3.

---

## 6. Day 2: late events and refunds

```
== Step 3: day 2 lands (with late events and refunds for day 1) ==
    landed events_2026-03-02.json: 2078 events (1000 new orders, 39 late DELIVERED for yesterday, 19 refunds, 20 duplicates)
    events_2026-03-02.json -> bronze v1 WRITE (numOutputRows=2078)
    bronze events: 4098, after dropping duplicate event_ids: 4058
    orders (latest event each): 2000
    silver v3 MERGE: numTargetRowsInserted=1000, numTargetRowsUpdated=58, numTargetRowsCopied=942
    silver by status: {'CANCELLED': 179, 'DELIVERED': 1765, 'OUT_FOR_DELIVERY': 37, 'REFUNDED': 19}
    silver v3 -> v3 changes: {'insert': 1000, 'update_postimage': 58, 'update_preimage': 58}
    rebuilt gold for 2 date(s): 2026-03-01, 2026-03-02
    order_date    orders  delivered  refunded    revenue
    2026-03-01      1000        894        19     394508
    2026-03-02      1000        871         0     389568
```

Check the numbers:
- **58 updates = 39 late deliveries + 19 refunds**, all for 1 March orders.
- 1 March delivered went from 874 to **894**: +39 late deliveries, −19 that are now refunded. 874 + 39 − 19 = 894. ✓
- The change feed touched both dates, so gold rebuilt **2026-03-01 and 2026-03-02** and nothing else. A naive "gold for today only" job would have left 1 March wrong forever.

---

## 7. Day 3

```
    landed events_2026-03-03.json: 2070 events (1000 new orders, 37 late DELIVERED for yesterday, 13 refunds, 20 duplicates)
    silver v4 MERGE: numTargetRowsInserted=1000, numTargetRowsUpdated=50, numTargetRowsCopied=1950
    rebuilt gold for 2 date(s): 2026-03-02, 2026-03-03
    order_date    orders  delivered  refunded    revenue
    2026-03-01      1000        894        19     394508
    2026-03-02      1000        895        13     401124
    2026-03-03      1000        886         0     397159
```

50 = 37 + 13. Gold rebuilt 2 and 3 March. 1 March was not touched (no changes for it).

---

## 8. The incident drill: a bug, then RESTORE

[04_bad_write_and_restore.py](project/pipeline/04_bad_write_and_restore.py) simulates a buggy deploy:

```
    last good silver version: v4
    buggy job ran: UPDATE ... SET total_amount = total_amount * 100 WHERE order_date = 2026-03-03
    silver v5 -> v5 changes: {'update_postimage': 1000, 'update_preimage': 1000}
    rebuilt gold for 1 date(s): 2026-03-03
    2026-03-03      1000        886         0   39715900        ← the dashboard is now 100× wrong
    silver history (last 3):
      v5 UPDATE   numUpdatedRows=1000
      v4 MERGE    numUpdatedRows=-
      v3 MERGE    numUpdatedRows=-
    RESTORE -> silver v6 (num_removed_file_count=1, num_restored_file_count=1)
    what RESTORE wrote to the change feed: {'delete': 3000, 'insert': 3000}
    revenue for 2026-03-03 in silver now: 397159
    rebuilt gold for 3 date(s): 2026-03-01, 2026-03-02, 2026-03-03
    2026-03-03      1000        886         0     397159        ← healed
```

What to learn from it:
1. **Gold faithfully copied the bug.** Incremental pipelines spread mistakes quickly; that's why gold has checks (Ch 20).
2. **`DESCRIBE HISTORY` named the culprit**: v5, an `UPDATE` of 1,000 rows. On Databricks it would also show the user and job.
3. **`RESTORE` took one command** and copied no data.
4. **RESTORE's change feed is coarse**: it reported every row in the restored file as deleted and re-inserted (3,000 + 3,000), not "1,000 updates undone". Gold's logic didn't care: it saw changes on all 3 dates and rebuilt all 3 from silver. **Design downstream jobs to recompute from current state, not to apply deltas blindly**, and they survive restores.

---

## 9. Maintenance

```
== Step 6: maintenance (OPTIMIZE, VACUUM DRY RUN) ==
    bronze OPTIMIZE: files 3 -> 1 (removed 3, added 1)
    silver OPTIMIZE ZORDER BY (customer_id): files 1 -> 1 (removed 1, added 1)
    gold   OPTIMIZE: files 1 -> 1 (removed 0, added 0)
    bronze VACUUM DRY RUN (default 7 days): would delete 0 path(s)
    silver VACUUM DRY RUN (default 7 days): would delete 1 path(s)
            _change_data
    gold   VACUUM DRY RUN (default 7 days): would delete 0 path(s)
    silver history:
      v0  CREATE TABLE   v1-v4 MERGE   v5 UPDATE   v6 RESTORE   v7 OPTIMIZE
```

- Bronze had one file per day → compacted to 1.
- Silver is a single file already, but `ZORDER` rewrites it anyway (Z-order isn't incremental, lesson 10). Gold's `OPTIMIZE` had nothing to do.
- `VACUUM DRY RUN` deletes no data files: they're all minutes old, under the 7-day retention. On silver it lists the `_change_data` folder path itself.

---

## 10. Extend it (do at least two)

1. **Skip empty MERGEs.** Make silver read only bronze rows with `_ingested_at` after the last run (or bronze's CDF), and skip the `MERGE` when there are none. Check that step 2 then creates no silver version.
2. **Add a quarantine table.** Have the generator emit 0.5% events with `total_amount < 0` or a null `order_id`; route them to `silver_orders_quarantine` with a `reason` column (like Ch 6's project).
3. **SCD2 restaurants.** Load `data/reference/restaurants.csv` into a `dim_restaurant` SCD2 table with lesson 08's `MERGE`; change a restaurant's city in a second CSV and check you get two rows.
4. **Liquid clustering.** Re-create silver with `CLUSTER BY (order_date, city)` instead of the Z-order step. What changes in `DESCRIBE DETAIL`?
5. **Data quality gate.** Before gold is written, fail the run if any date's revenue moved more than 50% versus the previous version of gold (time travel!). Would it have caught the bug in step 5?
6. **Run it on Databricks Free Edition.** Replace `delta.\`path\`` with `workspace.foodrun.<table>`, put the landing files in a volume, and compare your numbers with this page.

---

## What to put in your portfolio README
- The diagram from section 1
- The table of planted problems and how each layer handles them
- The before/after numbers for the late events (874 → 894) and the incident drill (39,715,900 → 397,159)
- One paragraph on why gold recomputes changed dates from current silver instead of applying deltas

---

**Next:** [16: Practice Exercises](16-exercises.md)
