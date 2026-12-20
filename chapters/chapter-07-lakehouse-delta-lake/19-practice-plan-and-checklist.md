# 19: 2-Week Practice Plan & Completion Checklist

This chapter is the bridge between "I can click around Databricks" (Ch 6) and "I understand Spark" (Ch 8). Aim for: **I can open `_delta_log` and explain every line, and I can say why a table is slow from `DESCRIBE DETAIL` alone.**

---

## Daily routine (about 1–1.5 hours)

| Time | Activity |
|---|---|
| 30 min | Read one lesson |
| 20 min | Run its lab (`./run_labs.sh NN`) and match your output to the lesson |
| 15 min | Do the lesson's "Try it" |
| 10 min | 3 interview questions from [18](18-interview-questions.md) out loud |

> 💡 For any table you meet, ask: **What format? How many files and how big? How is it laid out? How far back can I time travel? Who changes it, and how?**

---

## 2-week plan

| Week | Files | Practice | Milestone |
|---|---|---|---|
| **Week 1: formats and the log** | 01, 02, **03**, 04, 05, **06**, 07, **08** | Labs 01–08. Exercises A1–A7, B1–B9 | You can draw a Parquet file and a `_delta_log` from memory, and write an idempotent `MERGE` |
| **Week 2: layout, architecture, project** | 09, **10**, 11, **12**, 13, 14, **15** | Labs 09–14. Run `./run_local.sh`. Exercises C1–C7, D1–D7. Do two project extensions | You can explain the 874 → 894 change and the RESTORE drill without notes, and you know when to partition vs cluster |

Then start [Project 1](20-project-1-guide.md) alongside the course.

---

## Practice resources

| Resource | Good for |
|---|---|
| [Delta Lake docs](https://docs.delta.io/latest/index.html) | Every command, OSS behaviour |
| [Delta PROTOCOL.md](https://github.com/delta-io/delta/blob/master/PROTOCOL.md) | The exact log format (read "Actions" and "Checkpoints") |
| Databricks Free Edition | Running Part 2 SQL on Unity Catalog tables; trying `CLUSTER BY AUTO` and predictive optimization |
| DuckDB (`pip install duckdb`) | Quick Parquet inspection: `SELECT * FROM parquet_metadata('file.parquet')` |
| [PyIceberg docs](https://py.iceberg.apache.org/) | Lesson 14 without Java |
| *Delta Lake: The Definitive Guide* (O'Reilly) | Depth on everything in Part 2 |

### Design challenges (20 minutes each, no hints)
1. FoodRun's `rider_pings` table gets 2 billion rows a day. Design format, layout, retention and maintenance.
2. Finance needs month-end numbers frozen forever, but silver keeps changing with late events. Design it.
3. Analysts on Snowflake and engineers on Databricks need the same gold tables. Design the format and catalog setup.
4. A GDPR request arrives. Write the runbook for bronze, silver and gold, including CDF and time travel.

---

## Completion checklist (from the roadmap)

### 7.1 File formats ➕
- [ ] Row vs columnar storage (01)
- [ ] CSV, JSON, **Parquet**, Avro, ORC: when to use each (02, 03)
- [ ] Compression: Snappy, GZIP, ZSTD (04)

### 7.2 Delta Lake 🎓
- [ ] Transaction log (`_delta_log`), ACID guarantees (05, 06)
- [ ] Time travel (`VERSION AS OF`, `TIMESTAMP AS OF`) (07)
- [ ] `MERGE`, `UPDATE`, `DELETE` (08)
- [ ] Schema enforcement vs schema evolution (09)
- [ ] `OPTIMIZE`, `ZORDER`, `VACUUM` (10)
- [ ] **Liquid clustering** ➕ (11)
- [ ] Change Data Feed (CDF) ➕ (11, 15)
- [ ] Deletion vectors ➕ (11)

### 7.3 Partitioning 🎓
- [ ] When to partition, and over-partitioning problems (12)
- [ ] Partition pruning (12)
- [ ] Small-file problem and compaction (10, 12)

### 7.4 Lakehouse architecture ➕
- [ ] **Medallion architecture:** Bronze → Silver → Gold (13, 15)
- [ ] Open table formats compared: **Delta vs Iceberg vs Hudi** (14)
- [ ] Apache Iceberg basics (14)

### Proof you're done
- [ ] All labs run on your machine with matching row counts
- [ ] Mini project run, plus two extensions
- [ ] 25 of 30 exercises done without looking at solutions
- [ ] 35 of 45 interview questions answered out loud in under a minute each

---

**Next:** [20: Project 1 Guide: From Course Project to Portfolio Piece](20-project-1-guide.md)
