# 19: Practice Plan and Checklist

## 1-week plan (about 1.5–2 hours a day)

| Day | Do | Check yourself |
|---|---|---|
| 1 | Setup (`pip install -r requirements.txt`, Java 17). Lessons 01–03, labs 01 and 03. Exercises 1–5 | Can you write a conditional aggregation from memory? |
| 2 | Lessons 04–05 ⭐⭐, lab 04. Exercises 6–9 | Explain BHJ vs SMJ and why the 6-row table wasn't broadcast |
| 3 | Lesson 06, lab 06. Exercises 10–11 | Explain the `!=` NULL trap and IST vs UTC dates |
| 4 | Lessons 07–08 ⭐⭐, lab 08. Exercises 12–16 | Write top-N-per-group and latest-record dedup without notes |
| 5 | Lessons 09–11, labs 09–10. Exercises 17–19 | Save modes, dynamic overwrite, files per partition |
| 6 | Lessons 12–14, labs 12–13, `pytest`. Exercises 20–25 | Quarantine pattern; why UDFs are slow; write one test |
| 7 | Lesson 15: run the mini project, do one "Extend it" task. Interview questions out loud | Explain the run stats table as a reconciliation |

## Roadmap checklist (Chapter 9)

### 9.1 DataFrame basics 🎓
- [ ] Creating DataFrames, defining schemas (`StructType`) → [01](01-creating-dataframes-and-schemas.md)
- [ ] `select`, `withColumn`, `filter`, `drop`, `alias` → [02](02-select-withcolumn-filter.md)
- [ ] `groupBy`, `agg`, `orderBy` → [03](03-groupby-agg-pivot.md)
- [ ] Joins (all types) and join strategies → [04](04-joins-and-join-strategies.md)
- [ ] `union`, `unionByName` → [05](05-union-and-unionbyname.md)
- [ ] Handling nulls: `fillna`, `dropna`, `coalesce` → [06](06-nulls-dates-and-times.md)
- [ ] Date and time functions → [06](06-nulls-dates-and-times.md)
- [ ] **Window functions** in PySpark ⭐ → [07](07-window-functions.md)
- [ ] Deduplication (`dropDuplicates`, window + `row_number`) → [08](08-deduplication.md)

### 9.2 Spark SQL
- [ ] Temp views vs global temp views → [09](09-spark-sql-temp-views.md)
- [ ] Mixing SQL and the DataFrame API → [09](09-spark-sql-temp-views.md)

### 9.3 Read / write
- [ ] Reader / writer options, save modes → [10](10-read-write-save-modes-partitioning.md)
- [ ] `partitionBy`, `bucketBy` → [10](10-read-write-save-modes-partitioning.md), [11](11-dynamic-overwrite-and-bucketing.md)
- [ ] Dynamic partition overwrite → [11](11-dynamic-overwrite-and-bucketing.md)
- [ ] Reading bad records (`PERMISSIVE`, `DROPMALFORMED`, `FAILFAST`, `badRecordsPath`) → [12](12-bad-records.md)

### 9.4 UDFs
- [ ] Python UDFs vs Pandas UDFs vs built-in functions → [13](13-udfs-vs-pandas-udfs-vs-builtins.md)
- [ ] Why to avoid UDFs (performance) → [13](13-udfs-vs-pandas-udfs-vs-builtins.md)

### Extra (not in the roadmap list, but expected)
- [ ] Unit-testing PySpark with `assertDataFrameEqual` → [14](14-testing-pyspark-code.md)
- [ ] Built and ran the mini project → [15](15-mini-project-foodrun-etl.md)

## You're ready for Chapter 10 when you can...
- Write a join and say which strategy Spark will pick, then confirm with `explain()`
- Write top-N per group and "latest record wins" dedup from memory
- Explain why a partitioned write made too many files and fix it
- Quarantine bad records with a reason and source file
- Say why a UDF is slow and what you'd use instead

Next chapter: [Chapter 10: Semi-Structured & Complex Data](../chapter-10-semi-structured-complex-data/README.md)
