# 16: 1-Week Practice Plan & Completion Checklist

Goal: **you can draw the architecture, read a physical plan, and predict the stages and shuffles of a query before running it.**

## Daily routine (about 1.5 hours)

| Time | Activity |
|---|---|
| 40 min | Read 2 lessons |
| 30 min | Run their labs; open the Spark UI and find the same numbers |
| 20 min | 3 exercises + 3 interview questions out loud |

## The week

| Day | Lessons | Practice |
|---|---|---|
| 1 | 01, **02**, 03 | Lab 02; draw the architecture from memory; A1–A3 |
| 2 | **04** | Lab 04; predict jobs for 3 queries, then check in the UI; A4–A5 |
| 3 | **05** | Lab 05 and its Try-it 1; A6–A8 |
| 4 | **06**, 07 | Lab 06; `explain("formatted")` on your own queries; A9–A10 |
| 5 | 08, **09**, 10 | Labs 08–10; B1–B8 |
| 6 | 11, **12** | Lab 11; run the mini project; two extensions; C1–C7 |
| 7 | 15 | All 40 interview questions out loud; redo any you missed |

## Practice resources
| Resource | Good for |
|---|---|
| Spark UI on your laptop (http://localhost:4040) | Seeing jobs, stages, tasks and shuffles live |
| [Spark docs: cluster overview, RDD guide, tuning](https://spark.apache.org/docs/latest/) | Official reference |
| Databricks Free Edition | DataFrame labs in a notebook (RDD labs need local Spark) |
| *Learning Spark, 2nd ed.* Ch 1–3, 7 | The book version of this chapter |

## Completion checklist (from the roadmap)

### 8.1 Spark theory 🎓
- [ ] Spark architecture: driver, executors, cluster manager (02)
- [ ] SparkSession vs SparkContext (03)
- [ ] Jobs → stages → tasks (05)
- [ ] DAG and lazy evaluation (04)
- [ ] Transformations vs actions (04)
- [ ] **Narrow vs wide transformations** (shuffle) ⭐ (05)
- [ ] Catalyst optimizer and Tungsten engine (06)
- [ ] Deployment modes: client vs cluster (07)

### 8.2 Spark Core / RDD 🎓
- [ ] Creating RDDs, partitions (08)
- [ ] `map`, `flatMap`, `filter`, `reduceByKey`, `groupByKey` (09)
- [ ] `reduceByKey` vs `groupByKey` (classic interview question) (09)
- [ ] Broadcast variables and accumulators (10)
- [ ] Why DataFrames are preferred over RDDs (11)

### Proof you're done
- [ ] All labs and the mini project run on your machine
- [ ] You can explain the four-run table in lesson 12 without notes
- [ ] 20 of 25 exercises done without solutions
- [ ] 32 of 40 interview questions answered in under a minute each

---

**Next chapter:** [Chapter 9: Spark DataFrames & Spark SQL](../chapter-09-spark-dataframes-sql/README.md)
