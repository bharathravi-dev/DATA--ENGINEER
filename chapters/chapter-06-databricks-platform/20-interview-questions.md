# 20: Interview Questions: Databricks Platform

> **50 questions** on the Databricks platform: workspace and compute, ingestion, Unity Catalog, jobs, Lakeflow pipelines, bundles and SQL warehouses. Each question has the answer an interviewer wants to hear, kept short enough to say out loud.

> Difficulty: 🟢 basic · 🟡 intermediate · 🔴 senior. The number in brackets is the lesson with the full explanation.

> **How to practise:** cover the answer, say yours out loud in under a minute, then compare. For 🔴 questions, also give one trade-off and one example from the [mini project](17-mini-project-foodrun-lakehouse.md).

> Product names change often at Databricks (DLT → Lakeflow Declarative Pipelines, Repos → Git folders, Asset Bundles → Declarative Automation Bundles). In an interview, say the new name and mention the old one once. It shows you keep up. Answers with ⚠️ VERIFY depend on details not confirmed when these notes were written (2026-12-13).

**Contents:** [Platform, workspace & compute](#a-platform-workspace--compute-q1q10) · [Storage & ingestion](#b-storage--ingestion-q11q20) · [Unity Catalog & security](#c-unity-catalog--security-q21q30) · [Jobs, pipelines & bundles](#d-jobs-pipelines--bundles-q31q40) · [Warehouses, dashboards & scenarios](#e-warehouses-dashboards--scenarios-q41q50) · [Rapid-fire](#rapid-fire-round-answer-in-one-line)

---

## A. Platform, workspace & compute (Q1–Q10)

**Q1 🟢 What is Databricks, in one or two sentences?** *(01)*
A cloud data platform built around Apache Spark and Delta Lake. It gives you notebooks, compute, governance (Unity Catalog), orchestration (Jobs), pipelines and SQL warehouses in one place, so data engineers, analysts and ML engineers work on the same copy of the data. Databricks calls this a **lakehouse**: cheap files in cloud storage with warehouse features such as tables, ACID transactions and permissions on top.

**Q2 🟢 What is the difference between the control plane and the compute plane?** *(01)*
The **control plane** is run by Databricks: the web UI, notebooks, the job scheduler, Unity Catalog's metadata. The **compute plane** is where the machines that process data run. With **classic** compute those machines run in *your* cloud account; with **serverless** they run in Databricks' account. In both cases the data itself stays in cloud storage.

**Q3 🟢 What is a DBU?** *(01, 03)*
A **Databricks Unit**: the unit Databricks bills in, per hour of compute. The rate depends on the compute type (jobs compute is cheaper per DBU than all-purpose) and on features like Photon. With classic compute you pay twice: DBUs to Databricks and the virtual machines to your cloud provider. With serverless, one bill covers both.

**Q4 🟢 Name the main compute types and when you use each.** *(03, 16)*
**All-purpose** clusters for interactive notebook work. **Job compute** is created for one job run and deleted afterwards, so it's cheaper for scheduled work. **Serverless** compute for notebooks, jobs and pipelines starts in seconds and Databricks manages it. **SQL warehouses** run SQL queries for the SQL editor, dashboards and BI tools. Rule of thumb: never run a nightly production job on an all-purpose cluster.

**Q5 🟡 What do autoscaling and auto-termination do, and why do they matter?** *(03)*
**Autoscaling** adds workers when there is a backlog of work and removes them when they sit idle, between a min and max you set. **Auto-termination** shuts down a cluster after N idle minutes. Together they are the two simplest cost controls. The classic waste is an all-purpose cluster left running all weekend.

**Q6 🟡 Should workers be spot instances? What about the driver?** *(03)*
Spot machines are much cheaper but the cloud provider can take them back. If Spark loses a **worker**, it re-runs that worker's tasks elsewhere, so spot workers are fine. If it loses the **driver**, the whole job fails. The usual setup is an on-demand driver plus spot workers that fall back to on-demand.

**Q7 🟡 What is an LTS runtime, and what is Photon?** *(03)*
**Databricks Runtime (DBR)** is the bundle of Spark, Delta and libraries on a cluster. **LTS** versions get long-term support, so production jobs use them to avoid surprise upgrades. **Photon** is Databricks' C++ query engine. It speeds up SQL and DataFrame work (joins, aggregations, writes) without code changes, at a higher DBU rate. It doesn't speed up Python UDFs.

**Q8 🟡 What are the access modes, and which is the default?** *(03)*
**Standard** (formerly "shared"): many users share the cluster, each isolated from the others. It's the recommended default and works with Unity Catalog features like row filters. **Dedicated** (formerly "single user"): one user or group, for workloads Standard doesn't support, such as some low-level RDD or ML features. Older "no isolation" modes are legacy.

**Q9 🟢 How do notebooks mix languages, and how do you pass a parameter in?** *(02)*
A notebook has a default language. Magic commands change it per cell: `%sql`, `%python`, `%md`, `%sh`, `%pip`. `%run` runs another notebook inline. Parameters come in through **widgets** (`dbutils.widgets.text("run_date", "")` then `dbutils.widgets.get("run_date")`). A job sets the same widget values as task parameters, so one notebook works both interactively and in production.

**Q10 🟡 What are Git folders, and how do teams use them?** *(05)*
Git folders (formerly **Repos**) connect a workspace folder to a Git repo, so you can clone, branch, commit, pull and push from the UI. Each developer works on their own branch in their own folder. Changes reach `main` through a pull request, and production jobs run code from `main`, not from someone's personal folder. For full CI/CD, add bundles (Q38).

---

## B. Storage & ingestion (Q11–Q20)

**Q11 🟢 What are DBFS and volumes, and which should you use today?** *(04)*
**DBFS** was the original file-system view over storage (`dbfs:/...`). Its root and mounts are now legacy because they bypass Unity Catalog permissions. **Volumes** are Unity Catalog objects for files: `/Volumes/<catalog>/<schema>/<volume>/path`. They're governed by `GRANT READ VOLUME` / `WRITE VOLUME` like everything else. New work uses volumes for landing zones, reference files and checkpoints.

**Q12 🟢 What is `dbutils`? Name four of its modules.** *(04)*
A helper library available in notebooks. `dbutils.fs` lists, copies and removes files. `dbutils.widgets` handles parameters. `dbutils.secrets` reads secrets. `dbutils.notebook.run` runs another notebook with parameters and gets a return value. Jobs also use `dbutils.jobs.taskValues` to pass small values between tasks.

**Q13 🟡 Reading a CSV: why not just use `inferSchema=true`?** *(06)*
Inference reads the data an extra time, so it's slow on big files. It can also guess wrong: `"007"` becomes `7`, and a column with one bad value becomes a string. In production, give an **explicit schema** and decide what happens to bad rows. `mode=PERMISSIVE` keeps them in `_corrupt_record`, `DROPMALFORMED` drops them, `FAILFAST` stops the job. FoodRun keeps them and sends them to quarantine.

**Q14 🟢 What does "idempotent load" mean, and how does COPY INTO achieve it?** *(07)*
Running the load once or five times gives the same table: no duplicates. **COPY INTO** remembers which files it has already loaded (by path) and skips them on the next run. If the same command runs twice in a row, the second run loads 0 files. `COPY_OPTIONS ('force'='true')` ignores that memory, so use it with care.

**Q15 🟡 What is Auto Loader, and what does the checkpoint store?** *(08)*
Auto Loader is the `cloudFiles` streaming source. It finds **new** files in a folder and loads each file once. Usually it runs with `trigger(availableNow=True)`, which means "process what's new, then stop", so it works like a batch job. The **checkpoint** stores which files are done and the stream's progress. The **schema location** stores the inferred schema. Every stream needs its own checkpoint, and you never share one between streams.

**Q16 🟡 COPY INTO vs Auto Loader: how do you choose?** *(07, 08)*
Both load only new files. COPY INTO is a single SQL command and fine up to thousands of files. Auto Loader scales to millions of files. It can use file-event notifications instead of listing the folder, and it has schema inference and evolution. Databricks recommends Auto Loader as the default (⚠️ VERIFY current wording). In a Lakeflow pipeline you use Auto Loader.

**Q17 🔴 A new field appears in the source JSON. What does Auto Loader do?** *(08)*
It depends on `cloudFiles.schemaEvolutionMode`. The default, **addNewColumns**, makes the stream **fail once**, saves the new schema, and picks up the new column when you restart. That's why production jobs have retries. **rescue** never changes the schema: unknown fields go into the `_rescued_data` column. **failOnNewColumns** fails until someone changes the schema. **none** ignores the new field. FoodRun uses `rescue` in bronze, so a surprise field never stops the 06:00 run, and silver decides what to keep.

**Q18 🟡 How do you read a large database table over JDBC in parallel?** *(09)*
By default Spark opens **one** connection, so one task reads the whole table. Set `partitionColumn` (numeric, date or timestamp), `lowerBound`, `upperBound` and `numPartitions`: Spark splits the range into that many queries. The bounds only decide the split. They **don't filter**, so rows outside them still come in, all in the edge partitions. Also raise `fetchsize`, and don't set `numPartitions` higher than the source database can handle.

**Q19 🟡 What are Lakehouse Federation and Lakeflow Connect?** *(09)*
**Lakehouse Federation** registers an external database as a *foreign catalog* in Unity Catalog, so you can query it with SQL without copying data. It's good for exploring and small lookups, but it queries the source every time and keeps no history. **Lakeflow Connect** is a set of managed connectors that copy data in from databases and SaaS apps, often with CDC built in (⚠️ VERIFY the current list). Use it when a connector exists for your source.

**Q20 🔴 Walk me through bronze, silver and gold in FoodRun.** *(17)*
**Bronze** holds the raw orders exactly as they arrived, plus `_source_file` and `_ingested_at`: 3,039 rows. **Silver** has types fixed, bad rows sent to a quarantine table and duplicates removed: 3,015 good rows became 3,000 after dedup, and 24 went to quarantine (9 bad amount, 6 missing id, 6 unknown restaurant, 3 malformed). **Gold** holds business tables like daily revenue per city: Mumbai's delivered total was 418,250. Bronze lets you replay anything, silver is the clean truth, gold answers questions fast.

---

## C. Unity Catalog & security (Q21–Q30)

**Q21 🟢 What is Unity Catalog's three-level namespace?** *(10)*
`catalog.schema.object`, for example `foodrun_dev.silver.orders`. A **metastore** (one per region) holds catalogs. Catalogs hold schemas, and schemas hold tables, views, volumes, functions and models. A common pattern is one catalog per environment (`foodrun_dev`, `foodrun_prod`) and one schema per layer (`bronze`, `silver`, `gold`).

**Q22 🟡 Managed vs external tables: what's the difference, and when do you use each?** *(11)*
A **managed** table's files live in storage that Unity Catalog chooses and controls. `DROP TABLE` deletes the data too, though it can be recovered with `UNDROP` for a limited time (⚠️ VERIFY the window). Databricks can also optimise managed tables automatically. An **external** table points at a path you manage: `DROP` removes only the metadata, and the files stay. Default to managed. Use external when other tools must read the same files, or when data must stay at a fixed path.

**Q23 🟡 What are a storage credential and an external location?** *(11, 13)*
A **storage credential** wraps a cloud identity (an IAM role on AWS, a managed identity on Azure) that is allowed to read and write a bucket. An **external location** ties that credential to one path, such as `s3://foodrun-landing/`. Then you grant permissions on the location like any other object (`READ FILES`, `CREATE EXTERNAL TABLE`). Users never see the cloud keys.

**Q24 🟢 Which privileges does an analyst need to `SELECT` from `foodrun_prod.gold.daily_city_revenue`?** *(12)*
Three: `USE CATALOG` on `foodrun_prod`, `USE SCHEMA` on `foodrun_prod.gold`, and `SELECT` on the table (or on the schema, which covers every table in it). Missing either `USE` privilege is the most common "why can't I see it?" problem. Grant to **groups**, not people, so a new analyst only needs to join a group.

**Q25 🟡 How do privileges inherit?** *(12)*
They flow **down**: `SELECT` granted on a schema applies to every table in it now and every table created later. So does `SELECT` on a catalog. That makes grants short, but it also means a broad grant gives a lot of access. Each object also has an **owner**, who can grant on it and drop it. Production objects should be owned by a group or a service principal, not a person who might leave.

**Q26 🔴 Each city manager must see only their own city's orders. How?** *(12)*
Add a **row filter**: a SQL function that returns true when a row may be shown, e.g. `is_account_group_member('admins') OR city = <the user's city>`. Attach it with `ALTER TABLE ... SET ROW FILTER`. It applies everywhere: SQL editor, dashboards, Genie, notebooks. The alternative is one view per city, which means 4 views for FoodRun's 4 cities, then 40, then 400. Trade-off: the function runs on every query, so keep it simple, for example with a mapping table instead of a long `CASE`.

**Q27 🟡 How do you hide customer phone numbers from most users?** *(12)*
Add a **column mask**: a SQL function that returns the real value for an allowed group and something like `'XXXXXX' || right(phone, 4)` for everyone else. Attach it with `ALTER TABLE ... ALTER COLUMN phone SET MASK`. The data is unchanged and only the display differs. For many tables, tag-based (ABAC) policies scale better than one function per column (⚠️ VERIFY availability).

**Q28 🟡 What is lineage, and where do you find it?** *(12)*
A record of where each table's data came from and where it goes, down to the column. Unity Catalog captures it automatically from queries that run on Databricks. You can see it in Catalog Explorer, or query `system.access.table_lineage` and `system.access.column_lineage` (⚠️ VERIFY system tables are enabled on your workspace). It answers "if I change `silver.orders`, which dashboards break?"

**Q29 🟢 How do you keep a database password out of a notebook?** *(13)*
Put it in a **secret scope** (`databricks secrets create-scope`, `put-secret`) and read it with `dbutils.secrets.get(scope, key)`. The value never appears in code or Git, and Databricks shows `[REDACTED]` if you print it. Access is granted per scope, e.g. only the `foodrun-etl` group can `READ`. Limits: 1,000 secrets per scope, 128 KB per value.

**Q30 🟡 What should a production job run as?** *(13, 14)*
A **service principal**: an identity for automation, not a person. If the job runs as you, it breaks when you leave or your access changes, and the audit log can't tell your clicks from the job's work. Grant the service principal exactly the privileges the pipeline needs, and set it as the job's "run as".

---

## D. Jobs, pipelines & bundles (Q31–Q40)

**Q31 🟢 What is a Databricks job, and what's in it?** *(14)*
A scheduled or triggered workflow made of **tasks** (a notebook, Python script, SQL, pipeline, dbt, another job...) joined by `depends_on` into a DAG. Each task has compute, parameters, retries and timeouts. The job has triggers, notifications and a "run as" identity. FoodRun's `foodrun-daily` job runs `bronze_autoloader` (notebook, 2 retries) then `refresh_pipeline` (pipeline task) at 06:00 India time. Lesson 14 also adds an `alert_team` task that runs only when something failed.

**Q32 🟡 What triggers can start a job?** *(14)*
A **schedule** (cron, with a time zone). **File arrival**: when new files land in a storage path, checked about every minute. **Table update**: when a source table changes. **Continuous**: start a new run as soon as the last one ends. Plus manual and API runs. For FoodRun's daily files, a schedule is simplest. File arrival suits files that come at unpredictable times.

**Q33 🟡 A task depends on two others. When does it run?** *(14)*
It depends on its `run_if` setting. The default, **ALL_SUCCESS**, runs only if all the tasks it depends on succeeded. The others are `AT_LEAST_ONE_SUCCESS`, `NONE_FAILED`, `ALL_DONE`, `AT_LEAST_ONE_FAILED` and `ALL_FAILED`. Use `ALL_DONE` for a cleanup or notification task that must run even after a failure. For if/else logic there is a **Condition** task, and for loops a **For each** task.

**Q34 🟡 How do tasks pass values to each other, and how does a task know the run date?** *(14)*
Small values (up to 48 KiB) go through **task values**: `dbutils.jobs.taskValues.set("rows", 3000)` in one task, and the next task reads it, e.g. `{{tasks.ingest.values.rows}}`. The run date comes from **dynamic value references** such as `{{job.start_time.iso_date}}`. Data itself goes through tables, never task values.

**Q35 🔴 Task 3 of 5 failed at 06:20. What do you do?** *(14)*
Read the failed task's output and error first, fix the cause, then use **Repair run**. It re-runs only the failed task and the tasks after it, so tasks 1–2 aren't repeated and you don't pay for them twice. For the re-run to be safe, every task must be **idempotent** (Q14): COPY INTO, Auto Loader checkpoints and `MERGE` or overwrite-by-date make it so. Then prevent it next time: add retries for flaky errors and an alert for the rest.

**Q36 🟢 What are Lakeflow Declarative Pipelines?** *(15)*
The new name for **Delta Live Tables (DLT)**. You declare *what* each table should contain, with `@dp.table` / `@dp.materialized_view` in Python (`from pyspark import pipelines as dp`) or `CREATE STREAMING TABLE` / `CREATE MATERIALIZED VIEW` in SQL. The pipeline works out the order, creates the tables, handles retries and checkpoints, and records everything in an event log. Old `import dlt` code still works. An open-source version, Spark Declarative Pipelines, is in Spark 4.1.

**Q37 🟡 Streaming table vs materialized view?** *(15)*
A **streaming table** processes each new input row **once** and appends it. It suits bronze and silver loads from files or Kafka. A **materialized view** stores the result of a query and keeps it up to date when sources change, recomputing only what changed where it can. It suits gold aggregates such as revenue per city. Rule of thumb: append-only input → streaming table, joins and aggregates → materialized view.

**Q38 🟡 What are expectations? Name the three kinds.** *(15)*
Data quality rules on a pipeline table. `@dp.expect` **keeps** bad rows and just counts them (warn). `@dp.expect_or_drop` **drops** them. `@dp.expect_or_fail` **stops** the update. The counts appear in the event log and the pipeline UI. FoodRun's silver table drops rows with a missing `order_id`, a non-positive amount or an unparsed timestamp, and only *warns* on an unknown status. Expectations drop bad rows; they don't save them, so use a separate quarantine table if you need to inspect them.

**Q39 🔴 How do you keep a restaurants table in sync with a CDC feed and keep history?** *(15)*
Use **AUTO CDC** (formerly `APPLY CHANGES`): `create_auto_cdc_flow` with `keys=["restaurant_id"]`, `sequence_by` set to the change timestamp, and `stored_as_scd_type=2`. It handles out-of-order events and deletes, and adds `__START_AT` / `__END_AT` columns so you can ask "which city was restaurant 5 in on 2 March?". SCD Type 1 keeps only the latest row. Writing this yourself with `MERGE` is possible but full of edge cases. AUTO CDC needs serverless or the Pro/Advanced edition.

**Q40 🔴 What are bundles, and why would a team use them?** *(16)*
**Declarative Automation Bundles** (formerly Databricks Asset Bundles) define jobs, pipelines and dashboards as YAML in Git, next to the code. `databricks bundle validate / deploy / run / destroy` deploy them. **Targets** (`dev`, `prod`) give each environment its own catalog, compute and run-as identity. `mode: development` prefixes resource names per developer and pauses schedules (⚠️ VERIFY). The payoff is that prod is deployed by CI from `main`, the same way every time, reviewed in a pull request, never clicked together by hand.

---

## E. Warehouses, dashboards & scenarios (Q41–Q50)

**Q41 🟢 What is a SQL warehouse, and which type do you pick?** *(16)*
Compute built for SQL: the SQL editor, dashboards, Genie, and BI tools over JDBC/ODBC. **Serverless** starts in about 2–6 seconds and scales automatically. **Pro** and **Classic** run in your cloud account and take about 4 minutes to start. Pick serverless unless a network or policy rule forbids it. Size it by concurrency and query weight, and set a short auto stop.

**Q42 🟡 Dashboards are slow at 9 a.m. when everyone opens them. What do you check?** *(16)*
Is the warehouse cold (auto stop too short for a 9 a.m. rush)? Is it too small, or is its max cluster count too low for the number of users? Are the dashboard queries scanning silver instead of a small gold table? Fixes: point the dashboard at pre-aggregated gold tables, raise the max scaling, and keep the dashboard to a few datasets. The cheapest fix is usually a better gold table, not a bigger warehouse.

**Q43 🟢 What are AI/BI dashboards and Genie?** *(16)*
**AI/BI dashboards** are Databricks' built-in dashboards: datasets (SQL), charts, filters, then publish. **Genie** lets business users ask questions in plain English. It writes and runs the SQL, and always shows it. Both respect Unity Catalog grants, row filters and masks. Genie gives better answers when tables and columns have good comments, which is the data engineer's job.

**Q44 🟡 What is Databricks Connect?** *(16)*
A library that lets you write Spark code in your own IDE (VS Code, PyCharm) and run it on Databricks compute. You get breakpoints, a real debugger and your usual tools. The client version must match the compute's runtime (⚠️ VERIFY current rules). It's for development. Production code still runs as jobs, deployed with bundles.

**Q45 🔴 A colleague deleted the Auto Loader checkpoint folder. What happens on the next run?** *(08, 17)*
The stream has lost its memory, so it treats every file in the folder as new and **loads them all again**. Bronze ends up with duplicates. To recover, either rebuild bronze from scratch with a new checkpoint (full replay), or deduplicate downstream on the business key. FoodRun's silver dedups on `order_id`, so silver stays correct (in the pipeline version only for duplicates inside the watermark window), but bronze row counts double. To prevent it, keep checkpoints in a dedicated volume with tight `WRITE VOLUME` grants.

**Q46 🔴 Your monthly Databricks bill doubled. How do you find out why?** *(03, 12)*
Query `system.billing.usage` grouped by workspace, SKU, job and cluster, and compare with last month. Usual causes: all-purpose clusters running jobs or left on, no auto-termination, a pipeline switched to continuous mode, an oversized warehouse with a long auto stop, Photon turned on for work it doesn't speed up. Fixes: job compute or serverless for jobs, cluster policies that force auto-termination and max sizes, and tags on all compute so cost can be traced to a team.

**Q47 🔴 Thousands of tiny files are landing every hour. What problems does that cause, and how do you handle it?** *(08, 15)*
Listing a folder with millions of files is slow, and so is opening each tiny file. Downstream, tables made of many small files read slowly. Use Auto Loader with **file events** instead of directory listing, limit batch size with `cloudFiles.maxFilesPerTrigger`, and write bronze as a Delta table so later reads see fewer, larger files. Delta compaction (`OPTIMIZE`) is in Chapter 7. Also ask the producer: can they send files every 10 minutes instead of every second?

**Q48 🔴 Design FoodRun's lakehouse end to end in two minutes.** *(17)*
Files land in a Unity Catalog **volume**. A **Lakeflow pipeline** reads them with **Auto Loader** into bronze (streaming table, `rescue` mode). Silver applies **expectations**, quarantines bad rows and dedups on `order_id`. Gold holds **materialized views** for revenue by city and payment mix. A **job** runs it at 06:00 as a **service principal**, with retries and a failure alert. Analysts use a **serverless SQL warehouse** and an **AI/BI dashboard**, with **row filters** per city manager. Everything is defined in a **bundle** with `dev` and `prod` targets, deployed by CI.

**Q49 🔴 A pipeline update failed overnight. Where do you look, in what order?** *(15, 14)*
1) The **job run** page: which task failed and the error message. 2) The pipeline UI: which table, and whether an expectation failed (`expect_or_fail`). 3) The pipeline **event log**, queryable with `event_log(...)`, for flow progress, data quality counts and errors. 4) If it's a schema change, the Auto Loader schema location and `_rescued_data`. Then fix, re-run (Repair run), and add a check or alert so the same failure is caught earlier.

**Q50 🔴 When would you *not* choose Databricks?** *(01)*
When the data is small (a few GB) and fits in Postgres or DuckDB on one machine. When the team only writes SQL and already has a warehouse such as Snowflake or BigQuery that does the job. When cost and simplicity matter more than Spark-scale processing. A good answer names a trade-off: Databricks gives one platform for ETL, streaming, ML and BI with open formats, at the cost of more concepts and more cost tuning. Chapter 17 compares it with Snowflake.

---

## Rapid-fire round (answer in one line)

| Question | Answer |
|---|---|
| Old name of Lakeflow Declarative Pipelines? | Delta Live Tables (DLT) |
| Old name of Git folders? | Repos |
| Old name of Declarative Automation Bundles? | Databricks Asset Bundles (DABs) |
| Community Edition today? | Retired 1 Jan 2026; replaced by **Free Edition** (serverless, Python and SQL) |
| Path format of a volume? | `/Volumes/<catalog>/<schema>/<volume>/...` |
| Auto Loader source format name? | `cloudFiles` |
| Trigger that runs a stream like a batch? | `trigger(availableNow=True)` |
| Default Auto Loader schema evolution mode? | `addNewColumns` (fails once, then picks up the column) |
| Where do unknown fields go in `rescue` mode? | The `_rescued_data` column |
| Do JDBC `lowerBound`/`upperBound` filter rows? | No, they only decide the split |
| Privileges needed to read a table? | `USE CATALOG` + `USE SCHEMA` + `SELECT` |
| `DROP` on an external table deletes the files? | No, only the metadata |
| Function to read a secret? | `dbutils.secrets.get(scope, key)` |
| Default `run_if`? | `ALL_SUCCESS` |
| Re-run only the failed tasks? | Repair run |
| Expectation that drops bad rows? | `expect_or_drop` |
| New name of APPLY CHANGES? | AUTO CDC |
| Serverless SQL warehouse start time? | About 2–6 seconds (Pro/Classic about 4 minutes) |
| FoodRun silver rows / quarantine rows? | 3,000 / 24 |

**Next:** [21-practice-plan-and-checklist.md](21-practice-plan-and-checklist.md)
