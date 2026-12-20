# Chapter 7: Lakehouse, Delta Lake & File Formats ⭐

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-7-lakehouse-delta-lake--file-formats-) (Phase 1, Delta and partitions covered in the course 🎓, file formats and Iceberg added ➕).
> Previous: [Chapter 6: Databricks Platform](../chapter-06-databricks-platform/README.md) · Next: [Chapter 8: Spark Architecture & Core](../chapter-08-spark-architecture-core/README.md)
>
> **Before you start:** Finish Ch 6 (and Ch 4 for modeling). Needs Python, PySpark + Delta and Java 17 or 21; labs 01, 03, 04 and 14 need only Python; lab 21 adds the Iceberg runtime jar (downloaded on first run).

## Why this chapter matters

- **Every table you made in Chapter 6 was a Delta table.** This chapter opens the box: what a Parquet file looks like inside, what the `_delta_log` folder records, and why that makes `UPDATE`, `MERGE`, time travel and `RESTORE` possible on plain cloud files.
- **File layout decides speed and cost.** Picking Parquet over CSV, sorting or clustering data, and avoiding thousands of tiny files are often worth more than a bigger cluster. The labs here show it with real numbers: a one-column query reads 9% of a Parquet file, and a badly partitioned table is 28× bigger and 33× slower.
- **Interviewers love it.** "Row vs columnar?", "What is in the Delta log?", "OPTIMIZE vs VACUUM?", "Z-order vs liquid clustering?", "Delta vs Iceberg vs Hudi?" and "How do you undo a bad write?" come up in nearly every Databricks interview.
- **It's an architect decision.** Which table format a company standardises on, how it lays out data, and how it keeps history are choices that last ten years.

## How this chapter is organised

Every lesson has a lab in [project/labs/](project/labs/) that you can run on your laptop. The numbers in the lessons are the real output of those labs, saved in [project/results/labs/](project/results/labs/).

### Part 1: File formats
| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-row-vs-columnar-storage.md](01-row-vs-columnar-storage.md) ⭐ | Row vs column layout; why analytics wants columns; the 200,000-order size test | lab 01 | 1.5 hrs |
| [02-csv-json-avro-orc-parquet.md](02-csv-json-avro-orc-parquet.md) | Each format's strengths and traps; which one to pick where | lab 01 | 1.5 hrs |
| [03-parquet-internals.md](03-parquet-internals.md) ⭐ | Row groups, column chunks, pages, the footer, dictionary encoding, min/max stats | lab 03 | 2 hrs |
| [04-compression.md](04-compression.md) | Snappy, LZ4, GZIP, ZSTD: size vs speed, and splittability | lab 04 | 1 hr |

### Part 2: Delta Lake 🎓
| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [05-why-table-formats.md](05-why-table-formats.md) | What breaks with a folder of Parquet files: crashed writes, no UPDATE, no history | lab 05 | 1 hr |
| [06-transaction-log-and-acid.md](06-transaction-log-and-acid.md) ⭐⭐ | `_delta_log`, commits, actions, checkpoints, optimistic concurrency, ACID | lab 06 | 2.5 hrs |
| [07-time-travel-and-restore.md](07-time-travel-and-restore.md) ⭐ | `VERSION AS OF`, `TIMESTAMP AS OF`, `DESCRIBE HISTORY`, `RESTORE` | lab 07 | 1.5 hrs |
| [08-update-delete-merge.md](08-update-delete-merge.md) ⭐⭐ | `UPDATE`, `DELETE`, `MERGE` upserts, `NOT MATCHED BY SOURCE`, the duplicate-source error | lab 08 | 2.5 hrs |
| [09-schema-enforcement-and-evolution.md](09-schema-enforcement-and-evolution.md) ⭐ | Enforcement, `mergeSchema`, `overwriteSchema`, MERGE auto-merge, column mapping | lab 09 | 2 hrs |
| [10-optimize-zorder-vacuum.md](10-optimize-zorder-vacuum.md) ⭐ | Small files, `OPTIMIZE`, data skipping, `ZORDER`, `VACUUM` and its retention trap | lab 10 | 2 hrs |
| [11-liquid-clustering-cdf-deletion-vectors.md](11-liquid-clustering-cdf-deletion-vectors.md) ⭐ | Liquid clustering, Change Data Feed, deletion vectors, predictive optimization | lab 11 | 2 hrs |

### Part 3: Layout & architecture
| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [12-partitioning-and-small-files.md](12-partitioning-and-small-files.md) ⭐ 🎓 | When to partition, partition pruning, over-partitioning, the small-file problem | lab 12 | 2 hrs |
| [13-medallion-architecture.md](13-medallion-architecture.md) ⭐ | Bronze → silver → gold: what each layer holds, who uses it, and the rules | — | 1.5 hrs |
| [14-iceberg-hudi-and-choosing-a-format.md](14-iceberg-hudi-and-choosing-a-format.md) | Iceberg's metadata tree and hidden partitioning; Hudi; Delta vs Iceberg vs Hudi; UniForm | lab 14 | 2 hrs |

### Part 4: Build it & practise
| File | What it is |
|---|---|
| [15-mini-project-foodrun-delta-lakehouse.md](15-mini-project-foodrun-delta-lakehouse.md) ⭐⭐ | **Mini project:** three days of FoodRun order *events* (late events, refunds, duplicates) → bronze → silver with `MERGE` and Change Data Feed → gold rebuilt only for changed dates → a buggy job undone with `RESTORE` → maintenance. Real run, real numbers |
| [16-exercises.md](16-exercises.md) | 30 exercises: formats, the log, DML, layout, design |
| [17-solutions.md](17-solutions.md) | Solutions to every exercise and "Try it" question |
| [18-interview-questions.md](18-interview-questions.md) | 45 interview questions with answers and a rapid-fire round |
| [19-practice-plan-and-checklist.md](19-practice-plan-and-checklist.md) | 2-week plan and the roadmap checklist |
| [20-project-1-guide.md](20-project-1-guide.md) ⭐ | How to turn the course's **Project 1** into a portfolio piece (medallion, SCD2, Unity Catalog, workflow, README) |

### Part 5: 2026 updates
| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [21-iceberg-v3-deep-dive.md](21-iceberg-v3-deep-dive.md) | Iceberg format v3: deletion vectors in Puffin files, row lineage (`_row_id`), VARIANT, default values, in-place upgrade from v2 | lab 21 | 1.5 hrs |

## How to use this chapter
1. **Set up once:** `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`. Labs 01, 03, 04 and 14 need only Python. Lab 21 starts Spark with Iceberg instead. The rest start Spark with Delta Lake, so they need **Java 17 or 21** (`brew install openjdk@17` on a Mac).
2. **Read a lesson, then run its lab:** `./run_labs.sh 06` runs lab 06 and saves its output. Compare with [results/labs/](project/results/labs/). Sizes can differ by a few bytes between library versions; row counts should match exactly.
3. **Then run the mini project:** `./run_local.sh`. It takes about two minutes.
4. **Databricks Free Edition works too.** Every SQL statement in Part 2 runs in a Free Edition notebook on a Unity Catalog table. Swap `delta.\`/path\`` for a table name like `workspace.default.orders`.
5. Anything not checked against the official docs, or that differs between open-source Delta and Databricks, is marked **⚠️ VERIFY**.

## Learning path
```
01 Row vs column ─► 02 Formats ─► 03 PARQUET INSIDE ⭐ ─► 04 Compression
                                                            │
      ┌─────────────────────────────────────────────────────┘
      ▼
05 Why table formats ─► 06 THE LOG ⭐⭐ ─► 07 Time travel ─► 08 MERGE ⭐⭐ ─► 09 Schema
                                                                               │
      ┌────────────────────────────────────────────────────────────────────────┘
      ▼
10 OPTIMIZE / VACUUM ─► 11 Liquid, CDF, DVs ─► 12 Partitioning ─► 13 Medallion ─► 14 Iceberg & Hudi
                                                                                     │
      ┌──────────────────────────────────────────────────────────────────────────────┘
      ▼
15 MINI PROJECT ⭐⭐ ─► 16–19 Practice & interview ─► 20 Project 1 ─► 21 Iceberg v3 (2026)
```

## Where this connects
| Earlier | Later |
|---|---|
| Ch 1 SQL: `MERGE`, transactions and ACID (lesson 13) come back on files | Ch 8–9 Spark: how Spark reads Parquet in parallel and pushes filters down |
| Ch 4 Modeling: SCD Type 2 is built with Delta `MERGE` (lesson 08, Project 1) | Ch 11 Tuning: file sizes, data skipping and partition pruning with Spark UI numbers |
| Ch 5 Hive: partitions, ORC and the metastore are the ancestors of everything here | Ch 14 Streaming & CDC: Change Data Feed and `MERGE` inside `foreachBatch` |
| Ch 6 Databricks: Auto Loader wrote these tables; Unity Catalog governs them | Ch 17 Snowflake & BigQuery: micro-partitions and time travel are the warehouse version of the same ideas |

## Key references
| Resource | Why |
|---|---|
| [Delta Lake docs](https://docs.delta.io/latest/index.html) | Open-source Delta: every command in the labs |
| [Delta transaction log protocol](https://github.com/delta-io/delta/blob/master/PROTOCOL.md) | The exact rules for `_delta_log`. Read the "Actions" section after lesson 06 |
| [Databricks Delta docs](https://docs.databricks.com/aws/en/delta/) | Databricks-only features: predictive optimization, automatic liquid clustering |
| [Apache Parquet docs](https://parquet.apache.org/docs/) | The file format spec |
| [Apache Iceberg docs](https://iceberg.apache.org/docs/latest/) and [PyIceberg](https://py.iceberg.apache.org/) | Lessons 14 and 21 and their labs |
| [Iceberg table spec](https://iceberg.apache.org/spec/) | The v3 rules in lesson 21: deletion vectors, row lineage, VARIANT, defaults |
| [Apache Hudi docs](https://hudi.apache.org/docs/overview) | Lesson 14 |
| *Delta Lake: The Definitive Guide* (O'Reilly, 2024) | The book version of Part 2 |
