# 04: Join Tuning: BHJ vs SMJ vs SHJ, Threshold, Hints

> You met the join strategies in Ch 9 lesson 04. This lesson is about **cost**: measured times and shuffle bytes for each strategy on 4 million orders, how Spark estimates sizes, and a decision list for production joins.

## What you'll learn
- Measured: broadcast hash vs sort-merge vs shuffle hash on two join sizes
- What `autoBroadcastJoinThreshold` compares against (estimated in-memory size)
- Hints and when to use them; a join tuning checklist

**Lab:** [project/labs/lab_04_joins.py](project/labs/lab_04_joins.py) · output in [results/labs/lab_04_joins.txt](project/results/labs/lab_04_joins.txt)

---

## 1. Measured
4M orders × 1,000 restaurants, then group by city:
```
default (auto broadcast) [BroadcastHashJoin]   1.92s | stages  3 | tasks   24 | shuffle    1.6 KB
hint merge (sort-merge) [SortMergeJoin]        1.86s | stages  4 | tasks   40 | shuffle   25.8 MB
hint shuffle_hash [ShuffledHashJoin]           1.21s | stages  4 | tasks   40 | shuffle   25.8 MB
```
4M orders × 200,000 customers, group by segment:
```
default [BroadcastHashJoin]                    0.65s | stages  3 | tasks   24 | shuffle     373 B
F.broadcast(customers) [BroadcastHashJoin]     0.55s | stages  3 | tasks   24 | shuffle     373 B
hint shuffle_hash [ShuffledHashJoin]           1.03s | stages  4 | tasks   40 | shuffle   34.5 MB
```
The broadcast versions shuffle **bytes**, the others **26–35 MB**: the whole orders table moves. On one laptop the time gap is small (the "network" is memory). On a cluster, shuffle bytes cross the network and hit disk, and that difference is minutes.

ShuffledHashJoin edged out SortMergeJoin here because it skips sorting both sides; it needs one side's partition to fit in memory as a hash table, which is why Spark prefers SMJ by default (`spark.sql.join.preferSortMergeJoin=true`): SMJ can spill, SHJ historically couldn't do so gracefully.

## 2. What the threshold compares
```
restaurants  estimated    13.4 KB  -> broadcastable
customers    estimated   787.3 KB  -> broadcastable
orders       estimated    40.4 MB  -> too big
```
`spark.sql.autoBroadcastJoinThreshold` (default **10 MB**) is compared to the optimizer's **estimate** of the relation size after filters and projections. For files without statistics it starts from file size (scaled by a compression factor for some sources), which can be far off: a 50 MB Parquet file can be 300 MB in memory. Without column statistics a filter doesn't shrink the estimate (lesson 07). Python-created DataFrames are estimated as infinite (Ch 9 lesson 04).

Many teams raise the threshold to 50–200 MB on clusters with big executors, and Databricks/AQE use a runtime threshold. The hard limits: the broadcast is collected to the driver (driver memory), copied to every executor (memory × executors), and must finish within `spark.sql.broadcastTimeout` (300 s).

## 3. Hints
```python
big.join(F.broadcast(small), "k")            # or small.hint("broadcast")
big.join(small.hint("shuffle_hash"), "k")
big.join(small.hint("merge"), "k")
big.join(small.hint("shuffle_replicate_nl"), cond)   # nested loop, rare
```
Use a hint when **you know** something the optimizer doesn't: the dimension is small after a filter, the table has no stats. Remove hints that outlive their reason: a "small" table that grew to 5 GB with a broadcast hint will crash a job.

## 4. Join tuning checklist
1. **Filter and select before the join.** Fewer rows and columns into the shuffle.
2. **Broadcast small dimensions** (explicitly if estimates are wrong).
3. **Check the key**: same types on both sides (int vs string causes casts and can block pushdown), no duplicates on the dimension.
4. **Skewed key?** Lessons 05–06.
5. **Repeated joins on the same key**: pre-partition (`repartition(n, key)`) and cache once, or bucket (Ch 9 lesson 11).
6. **Non-equi joins**: add an equality component.
7. **Let AQE** convert SMJ→BHJ at runtime (lesson 07).

## Try it
1. Set `autoBroadcastJoinThreshold` to `-1` and rerun section 1's default. What strategy and shuffle size?
2. Filter customers to `segment = 'gold'` and check the estimated size. Did it shrink?
3. Join on `customer_id` cast to string on one side. Look at the plan.

## Key takeaways
- BHJ avoids shuffling the big side: bytes vs tens of MB here, minutes on clusters.
- The threshold compares Spark's estimate, which can be wrong both ways.
- Hint when you know better, and revisit hints as data grows.

Next: [05: Detecting data skew](05-detecting-skew.md)
