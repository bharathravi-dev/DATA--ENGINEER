# 06: Fixing Skew: Salting, AQE Skew Join, Broadcast ⭐⭐

> Three ways to fix the skewed join from lesson 05, measured on the same data with the same answer. The interview favourite is **salting**; in practice you try **broadcast** first and rely on **AQE** next, and salt when neither applies.

## What you'll learn
- Salting: how and why it works, and what it costs
- AQE skew join: what it does and its thresholds
- Broadcast: the cheapest fix when the other side is small
- Other fixes: isolate the hot key, filter NULL keys, two-phase aggregation

**Lab:** [project/labs/lab_05_skew.py](project/labs/lab_05_skew.py) (sections 3–6)

---

## The results
```
skewed SMJ (AQE off)     3.13s | stages 4 | tasks 37 | shuffle 37.3 MB | slowest stage: 16 tasks, median 0.09s, max 1.64s
salted SMJ (16 salts)    2.68s | stages 4 | tasks 85 | shuffle 47.3 MB | slowest stage: 16 tasks, median 0.30s, max 0.70s
AQE skew join            1.30s | stages 4 | tasks 40 | shuffle 37.3 MB | slowest stage:  4 tasks, median 0.35s, max 0.44s
broadcast hash join      0.95s | stages 3 | tasks 21 | shuffle    316 B | slowest stage:  4 tasks, median 0.51s, max 0.54s
Same answer: count=80,000,000, sum(price)=15,600,000,000 for every version
```

## Fix A: salting
```python
SALT = 16
o_s    = o.withColumn("salt", (F.abs(F.xxhash64("order_id")) % SALT).cast("int"))      # big side: random 0..15
menu_s = menu.crossJoin(spark.range(SALT).withColumnRenamed("id", "salt"))            # small side: copy x16
salted = o_s.join(menu_s, ["restaurant_id", "salt"])
```
Restaurant 1's 2.4M orders are spread over 16 keys `(1, 0) … (1, 15)`, so 16 partitions share the work. The other side must have every salt value, so it's replicated 16×.

Measured: the slowest task fell from 1.64 s to 0.70 s and the median rose (work is shared). Total time improved modestly on 4 cores; on a cluster with many cores waiting, it's the difference between 1 busy core and 16. The cost: **shuffle grew from 37 MB to 47 MB** (16 copies of the menu) and 85 tasks instead of 37.

Rules:
- Choose the salt count from the skew: enough to bring the hot key near the size of a normal partition.
- Salt **only the hot keys** if the replicated side is large: `when(restaurant_id.isin(hot), rand_salt).otherwise(0)` and replicate only those rows.
- For aggregations, salt in two phases: aggregate by `(key, salt)`, then by `key`.
- Use a deterministic salt (hash of an ID), not `rand()`, so task retries produce the same rows.

## Fix B: AQE skew join
```python
spark.conf.set("spark.sql.adaptive.enabled", "true")
spark.conf.set("spark.sql.adaptive.skewJoin.enabled", "true")                     # default true
# lab only (small data): defaults call a partition skewed above 256 MB AND 5x the median
spark.conf.set("spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes", "1m")
spark.conf.set("spark.sql.adaptive.advisoryPartitionSizeInBytes", "512k")
```
After the shuffle map stage runs, AQE sees the real partition sizes, **splits** the skewed partition into several smaller ones, and **replicates** the matching partition of the other side for each split, automatically. 37 tasks became 40 (the hot partition split into extra tasks) and the join stage no longer had a 1.6 s straggler: the slowest stage became the scan (0.44 s max). No code change, no extra shuffle.

Limits: it applies to sort-merge (and shuffle-hash) joins with a shuffle on both sides, splits only the side it can (not the preserved side of some outer joins), and decides by **bytes** (lesson 05's compression gotcha). It doesn't help windows or `collect_list`. ⚠️ VERIFY Databricks defaults, which differ by runtime.

## Fix C: broadcast
If the other side is small enough to broadcast, there's no shuffle of the big side, so there's no skewed partition at all: 0.95 s, 316 bytes of shuffle. **Try this first** for dimension joins.

## Other fixes
| Fix | When |
|---|---|
| **Filter NULL / default keys** before the join, handle them separately | "unknown" keys that never match anyway |
| **Isolate the hot key**: join hot rows via broadcast, the rest via SMJ, then `unionByName` | A few known hot keys, big other side |
| **Two-phase aggregation** with salt | Skewed `groupBy` with non-reducible aggregates (`collect_list`, `percentile`) |
| **Repartition** by a better key or more partitions | Skew caused by a poor partition key, not by data |
| Fix the **data model** | A dimension with duplicate keys is a bug, not skew |

## Interview story template
> "A daily orders job took 2 hours. The Stages tab showed 199 of 200 tasks finishing in a minute and one running for 90 minutes, with 40 GB shuffle read vs 200 MB median. A key count showed 35% of orders had `restaurant_id = 0` (unassigned). We filtered those out before the join and handled them separately, broadcast the restaurants dimension, and turned on AQE. The job dropped to 15 minutes." Use your own numbers from the mini project (lesson 12).

## Try it
1. Salt with 4 and with 64. Plot max task time and shuffle size against the salt count.
2. Salt only restaurant 1 (others get salt 0) and replicate only restaurant 1's menu rows. Compare shuffle bytes with full salting.
3. Run the AQE version with the default thresholds. Does it split anything? Why not?

## Key takeaways
- Broadcast first; AQE skew join next; salt when neither applies.
- Salting spreads a hot key over N partitions at the cost of replicating the other side N times.
- AQE splits skewed partitions at runtime by bytes; tune thresholds for your data size.
- Always check the answer is unchanged after a skew fix.

Next: [07: Adaptive Query Execution](07-adaptive-query-execution.md)
