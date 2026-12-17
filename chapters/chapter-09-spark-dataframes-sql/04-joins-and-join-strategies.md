# 04: Joins and Join Strategies ⭐⭐

> Joins are where Spark jobs get slow and where interviews get specific. This lesson has two halves: **what** each join type returns (on tables small enough to check by eye), and **how** Spark executes a join (broadcast hash, sort-merge, shuffle hash, nested loop) and how it chooses. The lab caught a surprise worth remembering: a 6-row table that Spark refused to broadcast.

## What you'll learn
- All join types: inner, left, right, full, semi, anti, cross
- Joining on a name vs an expression, and the ambiguous-column error
- The five physical join strategies and when Spark picks each
- Why size **estimates**, not real sizes, decide broadcast; hints

**Lab:** [project/labs/lab_04_joins_unions.py](project/labs/lab_04_joins_unions.py) · output in [results/labs/lab_04_joins_unions.txt](project/results/labs/lab_04_joins_unions.txt)

---

## 1. Join types, checked by eye

Customers 1, 2, 3 and orders for customers 1, 1, 3, 4:

```python
left  = spark.createDataFrame([(1, "Asha"), (2, "Ravi"), (3, "Meena")], "customer_id INT, name STRING")
right = spark.createDataFrame([(1, 101), (1, 102), (3, 103), (4, 104)], "customer_id INT, order_id INT")
left.join(right, "customer_id", how)
```

```
inner       3 rows  [(1,'Asha',101), (1,'Asha',102), (3,'Meena',103)]
left        4 rows  [... + (2,'Ravi',None)]
right       4 rows  [... + (4,None,104)]
full        5 rows  [... both]
left_semi   2 rows  [(1,'Asha'), (3,'Meena')]          customers WITH an order; left columns only; no duplicates
left_anti   1 rows  [(2,'Ravi')]                       customers with NO order
cross      12 rows  every customer x every order
```

| `how=` | Also accepted | Use for |
|---|---|---|
| `inner` | (default) | Facts with a matching dimension |
| `left` | `left_outer`, `leftouter` | Keep every fact even with a missing dimension |
| `right` | `right_outer` | Rare; flip it to a left join for readability |
| `full` | `outer`, `full_outer` | Reconciliation: what's in A, B, or both |
| `left_semi` | `semi` | `WHERE EXISTS`: filter by another table without duplicating rows |
| `left_anti` | `anti` | `WHERE NOT EXISTS`: find orphans, new records, missing keys |
| `crossJoin()` | `cross` | Calendars x stores, small lookup grids. Dangerous on big tables |

Notice customer 1 appears **twice** in inner/left: one row per match. A join on a non-unique key multiplies rows. "Revenue doubled after the join" is the most common join bug in reports: check `count()` before and after, and check the key is unique on the dimension side.

`left_semi` is not the same as `inner` + `select(left columns)` + `distinct()`: semi never multiplies rows and is cheaper. Use it whenever you only need "does a match exist?".

---

## 2. Join on a name, not an expression (when you can)

```python
j = left.join(right, left.customer_id == right.customer_id)   # expression
j.columns            # ['customer_id', 'name', 'customer_id', 'order_id']   two customer_id!
j.select("customer_id")
# [AMBIGUOUS_REFERENCE] Reference `customer_id` is ambiguous, could be: [`customer_id`, `customer_id`].
```

Fixes (both from the lab):
```python
left.join(right, "customer_id")                          # 1. join on the name -> one key column
l, r = left.alias("l"), right.alias("r")                 # 2. aliases, then pick
l.join(r, F.col("l.customer_id") == F.col("r.customer_id")).select("l.customer_id", "l.name", "r.order_id")
```

Name joins (`on="col"` or `on=["a", "b"]`) are an equi-join that keeps one copy of the key. Use expressions only for different column names or non-equi conditions. With an outer join on a name, the key column is `coalesce(left.key, right.key)`, which is what you want.

> **NULL keys never match** (`NULL = NULL` is NULL, lesson 06). If you must match NULLs, use `left.k.eqNullSafe(right.k)` (`<=>` in SQL).

---

## 3. How Spark executes a join

| Strategy | How | Needs | Shuffle? |
|---|---|---|---|
| **Broadcast hash join (BHJ)** | Send the small side to every executor; build a hash table; stream the big side past it | Equi-join; one side under `autoBroadcastJoinThreshold` (10 MB default) or hinted | **None** for the big side |
| **Sort-merge join (SMJ)** | Shuffle both sides by key, sort each partition, walk them together | Equi-join, sortable keys | Both sides |
| **Shuffle hash join (SHJ)** | Shuffle both, build a hash table per partition from the smaller side | Equi-join; side small enough per partition | Both sides, no sort |
| **Broadcast nested loop (BNLJ)** | Broadcast one side; compare every pair | Any condition (non-equi) | None, but O(n×m) compares |
| **Cartesian product** | Every pair, no broadcast | Non-equi, nothing small | Yes, and O(n×m) |

Spark's preference order for an equi-join: BHJ if a side is small enough → SMJ (default, `spark.sql.join.preferSortMergeJoin=true`) → SHJ if hinted or AQE converts. For a non-equi join: BNLJ if one side can be broadcast, otherwise Cartesian.

### What the lab saw
```
orders x restaurants (6 rows, built in Python): SortMergeJoin
    why? Spark's size estimate for restaurants = 9,223,372,036,854,775,807 bytes (unknown -> huge)
orders x restaurants read from Parquet         : BroadcastHashJoin
    size estimate now = 5,554 bytes (< 10 MB threshold -> broadcast)
Parquet table, auto-broadcast OFF              : SortMergeJoin
with F.broadcast() hint                        : BroadcastHashJoin
with .hint('shuffle_hash')                     : ShuffledHashJoin
non-equi join (amount between lo and hi)       : BroadcastNestedLoopJoin
non-equi join, no hint, broadcast OFF          : CartesianProduct
```

**The surprise is line 1.** Six restaurants, and Spark chose a sort-merge join with two shuffles. Spark decides from its **size estimate**, and a DataFrame built from Python objects (`createDataFrame` on a list, an RDD) has no statistics, so its estimate is `Long.MaxValue`. The same six rows written to Parquet and read back are estimated at 5,554 bytes and broadcast automatically.

In real pipelines the same thing happens when the small side is the result of a complex subquery, a UDF, or a table without stats. Three fixes:
1. **`F.broadcast(df)`** or `df.hint("broadcast")`: the explicit way. Use it when you *know* a side is small.
2. **Collect table statistics** (`ANALYZE TABLE ... COMPUTE STATISTICS`) so the optimizer knows.
3. **AQE** (on by default since Spark 3.2): after a shuffle stage runs, Spark knows the real size and can switch an SMJ to a BHJ at runtime (Ch 11). The labs turn AQE off where they want to see the planner's static choice.

> Don't broadcast something big. The small side is collected **to the driver** first, then shipped. A 2 GB "small" table becomes a driver OOM or a broadcast timeout (`spark.sql.broadcastTimeout`, 300 s). The hard limit is 8 GB per broadcast; the practical limit is far lower.

### Hints
```python
big.join(F.broadcast(small), "k")             # broadcast
big.join(small.hint("broadcast"), "k")        # same
big.join(small.hint("shuffle_hash"), "k")     # SHJ
big.join(small.hint("merge"), "k")            # SMJ
# SQL
spark.sql("SELECT /*+ BROADCAST(r) */ * FROM orders o JOIN restaurants r USING (restaurant_id)")
```

Hints are requests; Spark ignores one it can't honour (you can't broadcast the preserved side of an outer join: in `big LEFT JOIN small` only `small` can be broadcast).

### Non-equi joins are a trap
`orders.join(bands, (amount >= lo) & (amount < hi))` has no equality, so there's nothing to hash or sort on. With `bands` broadcast it's a BNLJ (10,000 × 3 comparisons: fine). Without the broadcast it became a **Cartesian product**. On 100 million orders × 100,000 promo windows that's 10¹³ comparisons. If a non-equi join is slow, add an equality key (e.g. join on `date` first, then filter on time ranges), or bucket the range into a key.

---

## 4. Reading the plan

```python
orders.join(F.broadcast(restaurants), "restaurant_id").explain()
```
```
== Physical Plan ==
*(2) Project [...]
+- *(2) BroadcastHashJoin [restaurant_id], [restaurant_id], Inner, BuildRight
   :- *(2) Filter isnotnull(restaurant_id)
   :  +- Scan ExistingRDD [...]
   +- BroadcastExchange HashedRelationBroadcastMode(...)
      +- *(1) Filter isnotnull(restaurant_id)
```
`BuildRight` = the right side is the hash table. `BroadcastExchange` = the broadcast. Two `Exchange hashpartitioning` lines feeding a `SortMergeJoin` = two shuffles. Notice Spark added `isnotnull(restaurant_id)` for you: NULL keys can't match an inner join, so they're filtered before the shuffle.

---

## Try it
1. Find customers who signed up but never ordered (anti join). How many?
2. Join orders to customers with `how="left"`. Is the row count still 10,000? Why must it be?
3. Write the restaurants to Parquet, set `spark.sql.autoBroadcastJoinThreshold` to `1000`, and join. Which strategy, and why?
4. Make a 1-million-row range join to a 100-row band table without a broadcast. Watch the time, then add `F.broadcast`.

## Key takeaways
- Know every join type's output; semi/anti filter without multiplying rows.
- Duplicate keys multiply rows: check counts and key uniqueness.
- Join on names to avoid ambiguous columns; NULL keys never match.
- Strategies: BHJ (no shuffle) > SMJ (two shuffles, default) / SHJ; non-equi → BNLJ or Cartesian.
- Spark broadcasts based on **estimates**. Python-built or stat-less DataFrames look infinite: use `F.broadcast` when you know better.

Next: [05: union and unionByName](05-union-and-unionbyname.md)
