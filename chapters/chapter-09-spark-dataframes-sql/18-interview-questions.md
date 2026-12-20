# 18: Interview Questions

> 40 questions asked in Spark / data engineering interviews about DataFrames and Spark SQL, with answers you can say out loud. ⭐ = asked very often. Numbers in answers come from this chapter's labs.

## DataFrame basics
**1. ⭐ What is a DataFrame in Spark? How is it different from a pandas DataFrame?**
A distributed, immutable table with a schema, split into partitions across executors, evaluated lazily through Catalyst. pandas is in-memory on one machine and eager. Spark DataFrames scale past one machine's memory; pandas is faster for small data.

**2. DataFrame vs Dataset vs RDD?**
RDD: low-level distributed collection of objects, no schema, no optimizer. Dataset (Scala/Java): typed objects plus the optimizer. DataFrame = `Dataset[Row]`, untyped rows with a schema; the only one in Python. Use DataFrames; RDDs only for rare low-level needs (Ch 8 lesson 11).

**3. ⭐ Why define a schema instead of `inferSchema`?**
Inference reads the data an extra time, can guess wrong (leading zeros, mixed types), and can change between runs. A declared schema is faster, stable, and needed to capture bad records with `_corrupt_record`.

**4. `select` vs `withColumn`?**
`withColumn` adds or replaces one column and keeps the rest; `select` defines the full output. Many `withColumn` calls in a loop build a deep plan and slow analysis; use one `select` or `withColumns`.

**5. Transformations vs actions? Give examples.**
Transformations (`filter`, `select`, `join`, `groupBy`) build the plan lazily. Actions (`count`, `show`, `collect`, `write`) run it. Each action runs at least one job.

## Aggregation
**6. ⭐ `count(*)` vs `count(col)` vs `countDistinct`?**
Rows; non-NULL values of col; distinct non-NULL values. In the lab: 10,000 / 9,813 payment methods / 2 distinct coupons.

**7. How does Spark execute `groupBy().sum()`?**
Partial aggregation in each partition (HashAggregate), shuffle the partials by key (Exchange), final aggregation. Like `reduceByKey`: only small partial results move.

**8. Why pass values to `pivot`?**
Otherwise Spark runs an extra job to find distinct values and may create thousands of columns. The list also fixes column order.

**9. When would you use `approx_count_distinct`?**
Distinct counts over huge data (users per day) where ~5% error is fine. HyperLogLog uses fixed small memory; exact distinct shuffles all values. Lab: exact 500, approx 494.

## Joins
**10. ⭐ List Spark's join types and what semi and anti do.**
inner, left, right, full, left_semi (left rows that have a match, left columns only, no duplication), left_anti (left rows with no match), cross. Semi/anti replace `EXISTS`/`NOT EXISTS`.

**11. ⭐ What join strategies does Spark have, and how does it choose?**
Broadcast hash join (small side under `autoBroadcastJoinThreshold`, 10 MB, or hinted), sort-merge join (default for large equi-joins, shuffles both sides), shuffle hash join (hint or AQE), broadcast nested loop and Cartesian for non-equi joins. AQE can switch SMJ to BHJ at runtime using real sizes.

**12. ⭐ How do you force a broadcast join? When shouldn't you?**
`F.broadcast(df)`, `df.hint("broadcast")` or `/*+ BROADCAST(t) */`. Not when the "small" side is large: it's collected to the driver and copied to every executor, risking driver OOM and broadcast timeouts. Can't broadcast the preserved side of an outer join.

**13. A 6-row table wasn't broadcast. Why?**
Spark uses size estimates. A DataFrame built from Python objects (or without statistics) is estimated at `Long.MaxValue` bytes. The same table read from Parquet was estimated at 5,554 bytes and broadcast. Fix with `F.broadcast`, table stats, or AQE.

**14. ⭐ Your revenue doubled after a join. What happened?**
Duplicate keys on the dimension side (or a wrong key) multiply fact rows. Check row counts before/after and key uniqueness. Joining orders to customers on city in the exercises turned 10,000 rows into 1.27 million.

**15. How do you handle the ambiguous column error after a join?**
Join on the column name (`on="id"`) so one key column remains, or alias both DataFrames and select qualified columns.

**16. Why are non-equi joins slow?**
No key to hash or sort, so Spark compares every pair: broadcast nested loop if one side is small, otherwise a Cartesian product. Add an equality key (e.g. date) or bucket the range.

**17. Do NULL keys match in a join?**
No; `NULL = NULL` is NULL. Use `eqNullSafe` (`<=>`) if NULLs must match. Spark adds `isnotnull(key)` filters before inner joins.

## Unions, NULLs, dates
**18. ⭐ `union` vs `unionByName`?**
`union` matches by position (silent corruption if column orders differ), `unionByName` by name, optionally filling missing columns with NULL. Both keep duplicates (UNION ALL).

**19. Why can `filter(col != 'X')` lose rows?**
Three-valued logic: comparisons with NULL return NULL, and filter keeps only true. Add `| col.isNull()` or use `~col.eqNullSafe('X')`. Lab: 3,963 vs 4,150.

**20. What's dangerous about `dropna()` with no arguments?**
It drops a row if any column is NULL. With an optional coupon column, it kept 1,497 of 10,000 orders.

**21. How does Spark handle time zones?**
`TIMESTAMP` is a UTC instant displayed in `spark.sql.session.timeZone`. Set the session zone to UTC, store UTC, convert with `from_utc_timestamp` for reports. `TIMESTAMP_NTZ` exists for wall-clock times.

## Windows and dedup
**22. ⭐ `row_number` vs `rank` vs `dense_rank`?**
On a tie: 1,2,3 vs 1,1,3 vs 1,1,2. Use `row_number` for top-1/dedup, `rank` for competitions, `dense_rank` for "top N distinct values".

**23. ⭐ How do you get the top N rows per group?**
`row_number()` over `Window.partitionBy(group).orderBy(metric desc, tie_breaker)` and `filter(rn <= N)`. Use `rank` if ties should all be included.

**24. Why did `rank()` give 1 and 2 for two equal amounts?**
The window's `orderBy` included a tie-breaker (order_id), so the rows weren't tied. Ranks tie only on the full ordering.

**25. ⭐ What does a window function cost? What's the danger of a window without `partitionBy`?**
A shuffle by the partition key plus a sort. Without `partitionBy`, all rows go to one partition on one core (Spark logs a warning).

**26. Default frame of a window with `orderBy`?**
`RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`: tied order values are all included, so running totals jump on ties. Use `rowsBetween` explicitly.

**27. ⭐ How do you de-duplicate, and which copy is kept?**
`distinct()` only removes identical rows. `dropDuplicates(cols)` keeps an arbitrary copy (exercise 16 got 119 and 120 on different runs). For a defined rule (latest `updated_at`), use `row_number` over the key ordered by the rule and keep `rn = 1`; across batches, `MERGE`.

## Spark SQL
**28. ⭐ Temp view vs global temp view vs table?**
Temp view: session-scoped named plan. Global temp view: application-scoped, accessed as `global_temp.name`. Table: persisted data in the catalog. Views store no data and re-run their query.

**29. Is Spark SQL slower or faster than the DataFrame API?**
Same. Both produce the same logical plan and go through Catalyst; the lab compared optimized plans and they were identical.

**30. How do you pass parameters to Spark SQL safely?**
Named parameters: `spark.sql("... WHERE x > :v", args={"v": 10})` (Spark 3.4+). Never f-strings (SQL injection, quoting bugs).

## Read / write
**31. ⭐ Explain the save modes.**
errorifexists (default, fail), ignore (silently skip), append (add; duplicates on re-run), overwrite (replace). None is idempotent and incremental; use Delta MERGE/replaceWhere.

**32. ⭐ What's dynamic partition overwrite?**
With `partitionOverwriteMode=dynamic`, overwrite replaces only partitions present in the new data. The default (static) deleted the other 6 days in the lab.

**33. `partitionBy` vs `bucketBy` vs `repartition`?**
`partitionBy` (writer): folders by value, for pruning. `bucketBy` (writer, `saveAsTable` only): N hashed files per partition so joins on the key skip shuffles. `repartition` (DataFrame): reshuffles in memory, controls task count and output files.

**34. ⭐ Why did my partitioned write create thousands of tiny files?**
Each task writes one file per partition value it holds: 200 tasks × 7 dates ≈ 1,400 files (exercise 19). `repartition("order_date")` first gave 7.

**35. How do you pick a partition column?**
Low cardinality, used in most filters, big enough partitions (~1 GB+). Never IDs. For smaller tables on Delta, consider clustering instead.

**36. ⭐ How do you handle corrupt records?**
PERMISSIVE with `_corrupt_record` in the schema, cache, split good/bad, write bad rows with reason and source file to quarantine, alert on a ratio. DROPMALFORMED loses data silently; FAILFAST stops the job. Databricks adds `badRecordsPath`.

**37. What changed with ANSI mode in Spark 4.0?**
On by default: invalid casts, overflow and division by zero throw errors instead of returning NULL. Use `try_cast`, `try_divide`, etc. where NULL is intended.

## UDFs and testing
**38. ⭐ Why avoid Python UDFs?**
Rows are serialized between the JVM and Python workers and the function runs per row; Catalyst can't optimize through them (no pushdown, no codegen). Lab: 3.6× slower than the built-in; a UDF filter pushed nothing into Parquet.

**39. Python UDF vs pandas UDF?**
pandas UDFs exchange Arrow column batches and run vectorized code once per batch: 1.4× the built-in vs 3.6× for the Python UDF in the lab. Use built-ins first, then pandas UDFs.

**40. How do you unit-test PySpark code?**
Write transforms as DataFrame → DataFrame functions, a session-scoped local SparkSession fixture (few shuffle partitions, UTC), small hand-made inputs, `assertDataFrameEqual`/`assertSchemaEqual`. Keep I/O in one function tested end-to-end on a temp folder.

---

## Scenario questions (practise answering in 2 minutes)
- "A daily job that joins 500 GB of orders to a 50 MB product table takes 2 hours. What do you check first?" (Plan: is it SMJ? broadcast the product table; check skew and file counts.)
- "After a re-run, yesterday's numbers doubled." (Append mode; use MERGE or dynamic overwrite; dedup rule.)
- "Finance and the app show different daily totals." (UTC vs local date; late updates; dedup rule; NULL handling.)

---

**Next:** [19: Practice Plan and Checklist](19-practice-plan-and-checklist.md)
