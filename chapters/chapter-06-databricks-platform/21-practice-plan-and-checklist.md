# 21: 2-Week Practice Plan & Completion Checklist

This file turns Chapter 6 into a day-by-day plan, plus a checklist that tells you when you're done.

You don't need to master every Databricks screen before the course's PySpark classes. Aim for "I can explain it and I've clicked through it once on Free Edition." The menus will keep changing names. The ideas (compute, storage, catalog, jobs) won't.

---

## Daily routine (about 1–1.5 hours alongside the course)

| Time | Activity |
|---|---|
| 40 min | Read one lesson. Type the code into a Free Edition notebook yourself; don't copy and paste |
| 20 min | Do that lesson's "Try it" section |
| 15 min | Do 2–3 exercises from [18](18-exercises.md), **or** answer 3 questions from [20](20-interview-questions.md) out loud |
| Always | For every feature, ask four questions: **Where does the data live? Which compute runs it? Who is allowed to see it? What happens when it runs again tomorrow?** |

> 💡 Those four questions cover the whole chapter. Storage and volumes answer the first, clusters and warehouses the second, Unity Catalog the third, and Auto Loader, jobs and pipelines the fourth.

---

## 2-week plan

| Week | Files | Practice | Milestone |
|---|---|---|---|
| **Week 1: Platform and ingestion** | 01, 02, **03**, 04, 05, 06, 07, **08**, 09 | Make a Free Edition account. Exercises A1–A8 and B1–B8. Run [`project/run_local.sh`](project/run_local.sh) on your laptop and check that you get bronze 3,039 → silver 3,000 | You can explain control plane vs compute plane, pick the right compute for a job, and explain why Auto Loader loads a file only once (the checkpoint) |
| **Week 2: Governance, orchestration and the project** | **10**, 11, 12, 13, **14**, **15**, 16, **17**, 20 | Exercises C1–C10 and D1–D6. Run Parts 5–6 of the mini project on Free Edition and compare your numbers with the local run. Answer 10 interview questions a day out loud | You can write a three-level name (`catalog.schema.table`), grant access to a group, and explain how the `foodrun-daily` job runs Auto Loader and then the pipeline |

**Bold** files are the ones to read most carefully. If you're short on time, do the bold ones first.

**If something on Free Edition doesn't work the way a lesson says,** don't get stuck. Free Edition is serverless only and some admin features are limited (the lessons mark these ⚠️ VERIFY). Write down what you saw, read the code in [`project/databricks/`](project/databricks/), compare it with the local results in [17](17-mini-project-foodrun-lakehouse.md), and move on.

### How the course phases connect

| Course phase | Use this chapter for |
|---|---|
| Phase 1: Databricks, Hive | Everything here. Chapter 5's Hive metastore becomes Unity Catalog, `LOAD DATA` becomes COPY INTO and Auto Loader, and managed vs external tables work the same way |
| Phase 2: PySpark | Notebooks, clusters and `spark.read` (lessons 02, 03, 06). Chapter 8 explains what Spark does *inside* the cluster you started here |
| Phase 3: Kafka, Cassandra, Airflow | Jobs and workflows (lesson 14) are Databricks' own scheduler. Compare them with Airflow, and compare Auto Loader's checkpoint with a Kafka consumer offset |

---

## Practice resources

| Resource | Good for |
|---|---|
| [Databricks Free Edition](https://docs.databricks.com/aws/en/getting-started/free-edition) | Running every lesson for free (serverless, Python and SQL) |
| Databricks documentation (docs.databricks.com) | The source of truth. Product names change often, so check here before you trust a blog post |
| Databricks Academy | Free self-paced courses, and the path to the Data Engineer Associate exam |
| Lakeflow Declarative Pipelines docs | Exact decorator and expectation syntax for lesson 15 |
| Declarative Automation Bundles docs (formerly Databricks Asset Bundles) | The `databricks.yml` reference for lesson 16 |
| *Delta Lake: The Definitive Guide* (O'Reilly) | Background for Chapter 7, and why Delta tables behave the way they do here |
| *Designing Data-Intensive Applications* by Martin Kleppmann | Batch vs stream, idempotent jobs and exactly-once ideas without a specific tool |

### Design challenges (try them with no hints, 20 minutes each)

1. FoodRun opens in 10 new cities and order files grow from 1,000 to 500,000 a day. What do you change in the bronze step, and what stays the same?
2. The finance team must see revenue but not customer phone numbers, and the Chennai team must see only Chennai orders. Design the grants, the row filter and the column mask.
3. The daily job failed at the pipeline task after Auto Loader finished. Explain what Repair run does, and why re-running bronze is safe even if you re-run everything.
4. Your manager asks, "Why pay for Databricks when we could run Spark ourselves?" Write a five-line answer that's fair to both sides.
5. A month after `tip_amount`, the order app adds another field, `delivery_rating`, without telling anyone. Walk through what happens in bronze under `addNewColumns` (the default) and under `rescue` (what FoodRun uses), and what someone has to do before the field reaches silver.

---

## Chapter 6 completion checklist

Tick an item only when you can do it **without looking at the notes**.

### Platform and workspace (lessons 01–05)
- [ ] I can explain what Databricks adds on top of open-source Spark, and what a lakehouse is in one sentence
- [ ] I can explain the control plane vs the compute plane, and where FoodRun's data actually sits
- [ ] I can create a notebook, switch languages with `%sql` and `%python`, and attach it to compute
- [ ] I can compare all-purpose, job and serverless compute, explain the access modes, and say what a DBU is
- [ ] I can explain why volumes replace the old DBFS root for files, and use `dbutils.fs.ls`
- [ ] I can link a Git folder, make a branch and commit a notebook change

### Ingestion (lessons 06–09)
- [ ] I can read CSV, JSON and Parquet, and explain why schema inference is slow and risky on big data
- [ ] I can write a COPY INTO statement and explain why running it twice doesn't load files twice
- [ ] I can write an Auto Loader stream with a schema location and a checkpoint, and say what each one stores
- [ ] I can name the schema evolution modes and say which one FoodRun's pipeline uses (`rescue`) and why
- [ ] I can choose between COPY INTO and Auto Loader for a given situation
- [ ] I can read a JDBC table in parallel with `partitionColumn`, and name the managed alternatives (Lakeflow Connect, Lakehouse Federation)

### Unity Catalog (lessons 10–12)
- [ ] I can explain the metastore → catalog → schema → table/volume hierarchy
- [ ] I can create a managed table and an external table, and say what `DROP TABLE` does to each
- [ ] I can explain storage credentials and external locations, and why they exist
- [ ] I can write `GRANT` statements for a group, and explain why you grant to groups, not people
- [ ] I can add a row filter and a column mask, and explain lineage and where to find it

### Orchestration and serving (lessons 13–16)
- [ ] I can store a password in a secret scope and read it with `dbutils.secrets.get`, and explain why it shows `[REDACTED]`
- [ ] I can build a two-task job with a dependency, a retry and a cron schedule
- [ ] I can explain `run_if` (for example `AT_LEAST_ONE_FAILED`), task values and Repair run
- [ ] I can write a Lakeflow pipeline with `@dp.table` and `@dp.materialized_view`, and explain streaming tables vs materialized views
- [ ] I can add expectations that warn, drop or fail, and say which ones FoodRun's silver table uses
- [ ] I can explain AUTO CDC and SCD type 1 vs type 2
- [ ] I can run `databricks bundle validate`, `deploy` and `run`, and explain dev vs prod targets
- [ ] I can pick a SQL warehouse type and build a small dashboard on a gold table

### Project (lesson 17)
- [ ] I generated the three days of FoodRun order files with `generate_orders.py`
- [ ] My local run got bronze 3,039 rows, quarantine 24 and silver 3,000
- [ ] My quarantine reasons matched: bad_amount 9, malformed 3, missing_order_id 6, unknown_restaurant 6
- [ ] My gold tables matched: delivered revenue Bangalore 354,544, Chennai 74,571, Hyderabad 328,361, Mumbai 418,250, and payment mix UPI 1,557, CARD 667, CASH 409
- [ ] I ran the Databricks version on Free Edition and compared the numbers, or wrote down exactly where and why it differed
- [ ] I deployed the job with the bundle, or wrote down why I couldn't

### Interview readiness
- [ ] I can answer all 50 questions in [20](20-interview-questions.md) out loud, without notes, in under 2 minutes each
- [ ] I can do the rapid-fire round in under 10 minutes
- [ ] I finished exercises A–D in [18](18-exercises.md) before reading [19](19-solutions.md)

---

## Portfolio checklist

- [ ] Put the mini project in its own GitHub repo, or a folder in your notes repo, with a README that has the bronze → silver → gold diagram, how to run it and the results table
- [ ] Add a screenshot of the Lakeflow pipeline graph and its expectation results, or the pasted event log output
- [ ] Add the `databricks.yml` bundle and one line in the README on how to deploy it
- [ ] Write a short note: "COPY INTO vs Auto Loader vs Lakeflow: when I'd use each", in your own words
- [ ] Fill in the "what I'd do differently on Databricks" section you added to your Chapter 5 project README (Chapter 5's portfolio checklist)

---

**Previous chapter:** [Chapter 5: Big Data Evolution, Hadoop & Hive](../chapter-05-big-data-hadoop-hive/README.md)
**Next chapter:** [Chapter 7: Lakehouse, Delta Lake & File Formats](../../DATA_ENGINEERING_ROADMAP.md#chapter-7-lakehouse-delta-lake--file-formats-) (detailed notes coming before the matching course class)
