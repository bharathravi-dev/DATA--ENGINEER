# Chapter 8: Spark Architecture & Core

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-8-spark-architecture--core) (Phase 2, covered in the course 🎓).
> Previous: [Chapter 7: Lakehouse, Delta Lake & File Formats](../chapter-07-lakehouse-delta-lake/README.md) · Next: [Chapter 9: Spark DataFrames & Spark SQL](../chapter-09-spark-dataframes-sql/README.md)
>
> **Before you start:** Finish Ch 7 (and Ch 5 for why Spark replaced MapReduce). Needs Python, PySpark and Java 17 or 21.

## Why this chapter matters

- **Everything in Phase 2 runs on this.** DataFrames, Spark SQL, tuning and streaming are all built on the same engine: a driver that plans, executors that run tasks, and shuffles between stages. If you can picture that, every later chapter is easier.
- **It's the #1 interview topic for Spark roles.** "Explain Spark architecture", "narrow vs wide transformations", "what triggers a new stage", "reduceByKey vs groupByKey", "what is Catalyst" and "client vs cluster mode" are asked in almost every data engineering interview.
- **It explains slow jobs.** Most performance problems (Ch 11) are shuffles, too many or too few tasks, or Python overhead. The labs here measure all three on your laptop.

## How this chapter is organised

Every lesson with a lab has real output in [project/results/labs/](project/results/labs/), produced with PySpark 4.0.5 in `local[4]` mode on 2026-12-15.

### Part 1: How Spark runs
| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-why-spark.md](01-why-spark.md) | What Spark is, what it replaced, where it runs today | — | 45 min |
| [02-architecture-driver-executors-cluster-manager.md](02-architecture-driver-executors-cluster-manager.md) ⭐ | Driver, executors, cluster manager, cores, slots; what `local[4]` really is | lab 02 | 1.5 hrs |
| [03-sparksession-vs-sparkcontext.md](03-sparksession-vs-sparkcontext.md) | The two entry points and how they relate | lab 02 | 45 min |
| [04-lazy-evaluation-and-the-dag.md](04-lazy-evaluation-and-the-dag.md) ⭐ | Transformations vs actions, the DAG, why `cache()` matters | lab 04 | 1.5 hrs |
| [05-jobs-stages-tasks-narrow-vs-wide.md](05-jobs-stages-tasks-narrow-vs-wide.md) ⭐⭐ | Jobs → stages → tasks; narrow vs wide; the shuffle, measured | lab 05 | 2.5 hrs |
| [06-catalyst-and-tungsten.md](06-catalyst-and-tungsten.md) ⭐ | The four plans, predicate pushdown, column pruning, whole-stage codegen | lab 06 | 2 hrs |
| [07-deployment-modes-and-spark-submit.md](07-deployment-modes-and-spark-submit.md) | Client vs cluster mode, cluster managers, `spark-submit` flags | project | 1.5 hrs |

### Part 2: Spark Core (RDDs)
| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [08-rdds-and-partitions.md](08-rdds-and-partitions.md) | What an RDD is, partitions, lineage, fault tolerance | lab 08 | 1.5 hrs |
| [09-rdd-transformations-reducebykey-vs-groupbykey.md](09-rdd-transformations-reducebykey-vs-groupbykey.md) ⭐ | `map`, `flatMap`, `filter`, pair RDDs; the classic question, with shuffle bytes | lab 09 | 1.5 hrs |
| [10-broadcast-variables-and-accumulators.md](10-broadcast-variables-and-accumulators.md) | Shared variables and the accumulator double-count trap | lab 10 | 1 hr |
| [11-why-dataframes-over-rdds.md](11-why-dataframes-over-rdds.md) ⭐ | Same query both ways; why DataFrames win (and when RDDs still appear) | lab 11 | 1 hr |

### Part 3: Build it & practise
| File | What it is |
|---|---|
| [12-mini-project-foodrun-spark-submit.md](12-mini-project-foodrun-spark-submit.md) ⭐⭐ | **Mini project:** a FoodRun daily report launched with `spark-submit` four ways (DataFrame, RDD, 200 shuffle partitions, AQE). Real jobs, stages, tasks and timings |
| [13-exercises.md](13-exercises.md) | 25 exercises |
| [14-solutions.md](14-solutions.md) | Solutions to every exercise and "Try it" |
| [15-interview-questions.md](15-interview-questions.md) | 40 interview questions with answers |
| [16-practice-plan-and-checklist.md](16-practice-plan-and-checklist.md) | 1-week plan and the roadmap checklist |

## How to use this chapter
1. **Setup once:** `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`. You need **Java 17 or 21** (`brew install openjdk@17`).
2. **Run the labs:** `./run_labs.sh` (all) or `./run_labs.sh 05` (one). Times will differ on your machine; plans, stage counts and row counts should match.
3. **Open the Spark UI** while a lab runs: add `input("press Enter")` before `spark.stop()` and open http://localhost:4040. The labs read the same numbers from the UI's REST API.
4. **Run the mini project:** `./run_local.sh`.
5. On Databricks, every DataFrame lab works in a notebook (skip `get_spark()`, use the built-in `spark`). RDD APIs are **not available on serverless or Standard access mode compute** (⚠️ VERIFY for your workspace), so run Part 2 locally.

## Learning path
```
01 Why Spark ─► 02 ARCHITECTURE ⭐ ─► 03 Session/Context ─► 04 LAZY + DAG ⭐ ─► 05 STAGES & SHUFFLE ⭐⭐
                                                                                    │
      ┌─────────────────────────────────────────────────────────────────────────────┘
      ▼
06 Catalyst & Tungsten ─► 07 spark-submit ─► 08 RDDs ─► 09 reduceByKey ⭐ ─► 10 Broadcast/accumulators ─► 11 Why DataFrames
                                                                                                             │
      ┌──────────────────────────────────────────────────────────────────────────────────────────────────────┘
      ▼
12 MINI PROJECT ⭐⭐ ─► 13–16 Practice & interview
```

## Where this connects
| Earlier | Later |
|---|---|
| Ch 5: MapReduce's map → shuffle → reduce is exactly a Spark wide transformation | Ch 9: the DataFrame API that sits on top of everything here |
| Ch 6: the clusters and serverless compute you started are drivers and executors | Ch 11: tuning is mostly about stages, shuffles, partitions and memory |
| Ch 7: Parquet stats and Delta file skipping are what Catalyst pushes filters into | Ch 12: `spark-submit`, EMR, Dataproc and cluster sizing |

## Key references
| Resource | Why |
|---|---|
| [Spark cluster mode overview](https://spark.apache.org/docs/latest/cluster-overview.html) | The official architecture page (lesson 02) |
| [RDD programming guide](https://spark.apache.org/docs/latest/rdd-programming-guide.html) | Part 2 |
| [Submitting applications](https://spark.apache.org/docs/latest/submitting-applications.html) | Lesson 07 |
| [Monitoring and the REST API](https://spark.apache.org/docs/latest/monitoring.html) | How the labs read stage metrics |
| *Learning Spark, 2nd ed.* (O'Reilly) | Ch 1–3 cover this chapter |
| *Spark: The Definitive Guide* (O'Reilly) | Deeper on internals |
