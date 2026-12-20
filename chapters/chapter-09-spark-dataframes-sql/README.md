# Chapter 9: Spark DataFrames & Spark SQL

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-9-spark-dataframes--spark-sql) (Phase 2, covered in the course 🎓).
> Previous: [Chapter 8: Spark Architecture & Core](../chapter-08-spark-architecture-core/README.md) · Next: [Chapter 10: Semi-Structured & Complex Data](../chapter-10-semi-structured-complex-data/README.md)
>
> **Before you start:** Finish Ch 8. Needs Python, PySpark and Java 17 or 21.

## Why this chapter matters

- **This is the code you'll write every day.** Selecting, joining, aggregating, windowing, de-duplicating and writing DataFrames is most of a Spark data engineer's job, on Databricks, EMR, Glue or Dataproc.
- **Most wrong numbers come from here.** NULL logic, duplicate join keys, arbitrary dedup, time zones and `overwrite` deleting partitions all cause silent errors. Each lesson shows the trap with real output.
- **Interviews test it with live coding.** "Top 3 per group", "latest record per key", "which join strategy", "temp vs global temp view", "why avoid UDFs" and "how do you handle corrupt records" come up constantly.

## How this chapter is organised

Every lab ran with PySpark 4.0.5 in `local[4]` on 2026-12-15; outputs are in [project/results/](project/results/). Lab numbers match the lesson they belong to.

### Part 1: DataFrame basics
| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-creating-dataframes-and-schemas.md](01-creating-dataframes-and-schemas.md) | Creating DataFrames; inferred vs DDL vs `StructType` schemas | lab 01 | 1 hr |
| [02-select-withcolumn-filter.md](02-select-withcolumn-filter.md) | Column expressions and the five core methods | lab 01 | 1 hr |
| [03-groupby-agg-pivot.md](03-groupby-agg-pivot.md) | `groupBy`/`agg`, conditional aggregation, `pivot`, count rules | lab 03 | 1.5 hrs |
| [04-joins-and-join-strategies.md](04-joins-and-join-strategies.md) ⭐⭐ | Every join type; BHJ, SMJ, SHJ, BNLJ; why a 6-row table wasn't broadcast | lab 04 | 2.5 hrs |
| [05-union-and-unionbyname.md](05-union-and-unionbyname.md) | Position vs name; missing columns | lab 04 | 30 min |
| [06-nulls-dates-and-times.md](06-nulls-dates-and-times.md) ⭐ | NULL logic traps; date/time functions; time zones | lab 06 | 1.5 hrs |
| [07-window-functions.md](07-window-functions.md) ⭐⭐ | Ranking, lag/lead, running totals, frames, cost | lab 08 | 2 hrs |
| [08-deduplication.md](08-deduplication.md) ⭐ | `distinct` vs `dropDuplicates` vs `row_number`; latest record wins | lab 08 | 1 hr |

### Part 2: Spark SQL
| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [09-spark-sql-temp-views.md](09-spark-sql-temp-views.md) | Temp vs global temp views, identical plans, parameterized SQL | lab 09 | 1 hr |

### Part 3: Reading and writing
| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [10-read-write-save-modes-partitioning.md](10-read-write-save-modes-partitioning.md) ⭐ | Options, save modes (measured), `partitionBy`, files per partition | lab 10 | 1.5 hrs |
| [11-dynamic-overwrite-and-bucketing.md](11-dynamic-overwrite-and-bucketing.md) | Static vs dynamic overwrite; `bucketBy` removes join shuffles | lab 10 | 1 hr |
| [12-bad-records.md](12-bad-records.md) ⭐ | PERMISSIVE / DROPMALFORMED / FAILFAST, `_corrupt_record`, ANSI mode | lab 12 | 1 hr |

### Part 4: UDFs and testing
| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [13-udfs-vs-pandas-udfs-vs-builtins.md](13-udfs-vs-pandas-udfs-vs-builtins.md) ⭐ | Why Python UDFs are slow, measured; pandas UDFs | lab 13 | 1 hr |
| [14-testing-pyspark-code.md](14-testing-pyspark-code.md) | pytest fixture, `assertDataFrameEqual`, a bug the tests caught | tests | 1 hr |

### Part 5: Build it & practise
| File | What it is |
|---|---|
| [15-mini-project-foodrun-etl.md](15-mini-project-foodrun-etl.md) ⭐⭐ | **Mini project:** messy CSV → quarantine → dedup → partitioned Parquet + reports, with 7 unit tests. Real run stats |
| [16-exercises.md](16-exercises.md) | 25 exercises |
| [17-solutions.md](17-solutions.md) | Solutions (all run, see `project/results/solutions.txt`) and "Try it" answers |
| [18-interview-questions.md](18-interview-questions.md) | 40 interview questions with answers |
| [19-practice-plan-and-checklist.md](19-practice-plan-and-checklist.md) | 1-week plan and the roadmap checklist |

## How to use this chapter
1. **Setup once:** `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`. You need **Java 17 or 21** (`brew install openjdk@17`).
2. **Run the labs:** `./run_labs.sh` (all) or `./run_labs.sh 04` (one). Row counts, plans and results should match; timings won't.
3. **Run the mini project and tests:** `./run_local.sh`.
4. **Check exercise answers:** `python solutions/solutions.py`.
5. On Databricks, every lab works in a notebook: skip `get_spark()` and use the built-in `spark`.

## Learning path
```
01 Create ─► 02 Select ─► 03 Aggregate ─► 04 JOINS ⭐⭐ ─► 05 Union ─► 06 NULLs & dates ⭐
                                                                            │
     ┌──────────────────────────────────────────────────────────────────────┘
     ▼
07 WINDOWS ⭐⭐ ─► 08 Dedup ⭐ ─► 09 Spark SQL ─► 10 Read/write ⭐ ─► 11 Overwrite/bucketing ─► 12 Bad records ⭐
                                                                                                 │
     ┌───────────────────────────────────────────────────────────────────────────────────────────┘
     ▼
13 UDFs ⭐ ─► 14 Testing ─► 15 MINI PROJECT ⭐⭐ ─► 16–19 Practice & interview
```

## Where this connects
| Earlier | Later |
|---|---|
| Ch 1: SQL joins, window functions (lesson 10), MERGE (lesson 12) | Ch 10: arrays, structs, maps, JSON in DataFrames |
| Ch 2: pytest (lesson 16) | Ch 11: tuning joins, skew, shuffle partitions, AQE |
| Ch 7: Delta MERGE, replaceWhere, partitioning and small files | Ch 12: Auto Loader, cloud storage, Glue/EMR |
| Ch 8: narrow vs wide, shuffles, Catalyst | Ch 14: the same DataFrame API in Structured Streaming |

## Key references
| Resource | Why |
|---|---|
| [PySpark API: DataFrame](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/dataframe.html) | Every method used here |
| [pyspark.sql.functions](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/functions.html) | Check here before writing a UDF |
| [Spark SQL guide: data sources](https://spark.apache.org/docs/latest/sql-data-sources.html) | Reader/writer options per format |
| [Join hints](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-hints.html) | Lesson 04 |
| [ANSI compliance](https://spark.apache.org/docs/latest/sql-ref-ansi-compliance.html) | Lesson 12 |
| [Testing PySpark](https://spark.apache.org/docs/latest/api/python/getting_started/testing_pyspark.html) | Lesson 14 |
| *Learning Spark, 2nd ed.* (O'Reilly), ch. 3–5 | DataFrames, SQL, data sources |
