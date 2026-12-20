# 06: The Catalyst Optimizer and the Tungsten Engine ⭐

> When you write a DataFrame query or SQL, Spark doesn't run it as written. **Catalyst** rewrites it into a better plan (filters earlier, fewer columns, smarter joins), and **Tungsten** runs that plan with compact binary memory and generated code. This is why a DataFrame query is usually faster than the same logic hand-written with RDDs. The lab prints every plan so you can watch Catalyst work.

## What you'll learn
- The four plans: parsed → analyzed → optimized logical → physical
- Rules you'll see: predicate pushdown, column pruning, constant folding, combining filters
- Reading a Parquet scan: `PushedFilters` and `ReadSchema`
- How a Python UDF blocks those optimisations
- Tungsten: off-heap binary rows, whole-stage code generation (`*(n)` in plans)
- Cost-based optimisation and AQE in one paragraph

**Lab:** [project/labs/lab_06_catalyst.py](project/labs/lab_06_catalyst.py) · output in [results/labs/lab_06_catalyst.txt](project/results/labs/lab_06_catalyst.txt)

---

## 1. The pipeline

```
 DataFrame code / SQL
        │
        ▼
 Parsed (unresolved) logical plan   "there's a column called city somewhere"
        │  Analyzer: look up tables and columns in the catalog, check types
        ▼
 Analyzed logical plan              "city is column #3, a string"
        │  Optimizer: rule-based rewrites (hundreds of rules)
        ▼
 Optimized logical plan             filters pushed down, columns pruned
        │  Planner: choose physical operators (join strategy, aggregation type)
        ▼
 Physical plan  ──► Tungsten: whole-stage codegen ──► RDD of tasks ──► executors
```

`df.explain(mode="extended")` prints all four. `df.explain()` prints only the physical plan. Other modes: `"formatted"` (easiest to read), `"cost"`, `"codegen"`.

---

## 2. Watching the optimizer move a filter

The query has the filter written **last**, after a join and a new column:

```python
q = (orders.join(restaurants, "restaurant_id")
     .withColumn("big", F.col("total_amount") > 800)
     .filter(F.col("city") == "Mumbai")
     .select("order_id", "name", "total_amount"))
```

**Analyzed plan** (what you wrote): the `Filter` sits above the join and the `big` column is computed.

```
Project [order_id, name, total_amount]
+- Filter (city = Mumbai)
   +- Project [..., (total_amount > 800) AS big]
      +- Project [...]
         +- Join Inner, (restaurant_id = restaurant_id)
```

**Optimized plan** (what Catalyst made):

```
Project [order_id, name, total_amount]
+- Join Inner, (restaurant_id = restaurant_id)
   :- Project [order_id, restaurant_id, total_amount]                 ← only 3 of 10 columns kept
   :  +- Filter ((isnotnull(city) AND (city = Mumbai)) AND isnotnull(restaurant_id))   ← moved BELOW the join
   :     +- LogicalRDD [order_id, ..., total_amount]
   +- Filter isnotnull(restaurant_id)                                   ← added: NULL keys never match
      +- LogicalRDD [restaurant_id, name]
```

Four rewrites, none of which you asked for:
1. **Predicate pushdown:** the city filter moved below the join, so only Mumbai orders get joined.
2. **Column pruning:** the unused `big` column vanished; orders are cut to 3 columns before the join.
3. **Null filtering for joins:** `isnotnull(restaurant_id)` on both sides, since NULL keys can't match an inner join.
4. **Collapsing projects:** three `Project` nodes became one.

The **physical plan** then picked a `SortMergeJoin` with an `Exchange` (shuffle) on each side.

---

## 3. Pushdown into the file reader

When the source is Parquet (or Delta, ORC, JDBC), Spark pushes filters and column lists **into the reader**:

```
== 2. Parquet scan: pushed filters and pruned columns ==
    PushedFilters: [IsNotNull(city), IsNotNull(total_amount), EqualTo(city,Mumbai), GreaterThan(total_amount,800)]
    ReadSchema: struct<order_id:bigint,city:string,total_amount:int>]
```

- `ReadSchema` lists only 3 of 10 columns: the reader never touches the others (Ch 7 lesson 01: Parquet reads only those column chunks).
- `PushedFilters` go to the Parquet reader, which uses row-group min/max stats to skip data (Ch 7 lesson 03). Delta also uses its per-file stats to skip whole files.
- Pushed filters are a *hint* to skip data; Spark still applies the filter afterwards, so results are always correct.

---

## 4. A Python UDF blocks pushdown

Same filter, written as a Python function:

```python
is_mumbai = F.udf(lambda c: c == "Mumbai", BooleanType())
spark.read.parquet(path).filter(is_mumbai("city"))
```

```
== 3. Same filter as a Python UDF ==
    +- BatchEvalPython [<lambda>(city#27)#34], [pythonUDF0#36]
    PushedFilters: []
```

Catalyst can't see inside a Python function, so nothing is pushed down: every row group of every file is read, shipped to a Python worker process (`BatchEvalPython`), evaluated, and sent back. Use built-in functions (`F.col("city") == "Mumbai"`) whenever possible. Ch 9 lesson on UDFs measures the cost.

---

## 5. Tungsten and whole-stage codegen

**Tungsten** (Spark 1.4–2.0) changed how the engine executes:
- **Binary row format** (`UnsafeRow`): rows stored as compact bytes, often off the JVM heap, not as Java objects. Less memory and almost no garbage-collection pressure.
- **Whole-stage code generation:** instead of calling one operator after another for each row (slow virtual calls), Spark **generates one Java function per stage** that does scan + filter + project + partial aggregate in a tight loop, then compiles it.
- **Vectorised reads:** Parquet/ORC columns read in batches (`ColumnarToRow`, `Batched: true`).

In a physical plan, `*(n)` marks operators fused into generated code block *n*:

```
*(2) HashAggregate(keys=[city], functions=[sum(total_amount)])
+- Exchange hashpartitioning(city, 8)
   +- *(1) HashAggregate(keys=[city], functions=[partial_sum(total_amount)])
      +- *(1) ColumnarToRow
         +- FileScan parquet [city,total_amount] Batched: true, ... ReadSchema: struct<city:string,total_amount:int>
```

Block 1 = read, convert, partial aggregate, all in one generated loop. Block 2 = the final aggregate after the shuffle. Operators without `*` (like `Exchange`, or Python UDFs) break the fused code.

**Photon** on Databricks (Ch 6) replaces this JVM codegen with a vectorised C++ engine for supported operators; the planning (Catalyst) is the same.

---

## 6. Cost-based optimisation and AQE

- **CBO** (cost-based optimiser): with table statistics (`ANALYZE TABLE t COMPUTE STATISTICS FOR ALL COLUMNS`), Catalyst can pick join orders and strategies based on estimated sizes. Off by default in open-source Spark (`spark.sql.cbo.enabled`).
- **AQE** (Adaptive Query Execution, on by default since Spark 3.2): re-plans **during** the run using real shuffle sizes: merges small partitions, switches to a broadcast join if one side turned out small, splits skewed partitions. Ch 11 covers it; the mini project shows it cutting 1,018 tasks to 23.

---

## Try it
1. Run the lab. In section 1, add `.filter("total_amount > 100")` *before* the join. Does the optimized plan look different from adding it after?
2. Write a query on the Parquet file with `F.col("order_ts").cast("date") == "2026-03-01"`. Is the filter pushed? Try `F.col("order_ts") >= "2026-03-01"` instead. Why the difference?
3. Use `explain(mode="formatted")` on query 4 of the lab. Which section lists the codegen IDs?
4. A colleague wraps every transformation in Python UDFs "for readability". Give two concrete costs, using this lesson's output.

Solutions: [14-solutions.md](14-solutions.md#06-catalyst-and-tungsten).

---

**Next:** [07: Deployment Modes and spark-submit](07-deployment-modes-and-spark-submit.md)
