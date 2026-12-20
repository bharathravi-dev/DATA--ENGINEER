# 14: Exercises

> Labs and the mini project are in [project/](project/); solutions in [15-solutions.md](15-solutions.md). Difficulty: 🟢 easy · 🟡 medium · 🔴 hard.

## A. Cloud platforms and sizing (lessons 01–02)
1. 🟢 Name the managed Spark service and the default object-storage URI scheme on AWS, Azure and GCP.
2. 🟢 Why should a scheduled production job run on a job cluster rather than an all-purpose cluster?
3. 🟡 Nodes have 32 vCPU and 256 GB. Using lesson 02's recipe, how many executors per node, how many cores each, and what `--executor-memory`?
4. 🟡 A job reads 300 GB; each 128 MB task takes about 40 s. How many cores do you need to finish in 30 minutes?
5. 🟡 Run A: 20 nodes for 30 minutes. Run B: 6 nodes for 90 minutes. Same node price. Which is cheaper, and what else would you consider?

## B. spark-submit and orchestration (lessons 03–04)
6. 🟢 In `spark-submit --master yarn --deploy-mode cluster app.py --date 2026-03-01`, which parts go to Spark and which to the app? Where does the driver run?
7. 🟡 A job sets `.config("spark.sql.shuffle.partitions", 50)` in code; ops pass `--conf spark.sql.shuffle.partitions=400`. Which wins, and why is that a problem?
8. 🟡 A job catches every exception, logs it and ends normally. What does the orchestrator show, and what's the fix?
9. 🟡 Add a task to [databricks_job.json](project/orchestration/databricks_job.json) that runs only after `quality_checks`, then re-run lab 04.
10. 🔴 Design the FoodRun daily pipeline for a company on Azure whose orders DB is an on-prem SQL Server. Which services do what?

## C. REST APIs (lessons 05–07)
11. 🟢 Which HTTP status codes should a client retry, and which not? Why add jitter to backoff?
12. 🟡 Extend `Client` with `max_total_seconds`: give up (raise) when the total waiting exceeds it. Test it against `PartnerAPI(rate=1)`.
13. 🟡 Why can't cursor pagination be fetched in parallel? Give two ways to parallelise an API read anyway.
14. 🟡 Lab 07: change the late update to 15 minutes behind. Which strategies catch it? What overlap would you choose and how would you justify it?
15. 🔴 Someone proposes: "Save the watermark first, then load, so we never re-read data." What breaks?
16. 🔴 Derive the watermark from `max(updated_at)` in silver instead of a state file. What does that fix, and does it fix late data?

## D. JDBC and connectors (lessons 08–09)
17. 🟢 What four options make a JDBC read parallel? What does `numPartitions` mean for the database?
18. 🟡 Lab 08 section 3: why did the last partition get 356,254 rows? How do you prevent it?
19. 🟡 Read only `status = 'DELIVERED'` orders for `city = 'Pune'` in parallel, with the filter running in the database.
20. 🟡 A JDBC write with `mode("overwrite")` "lost" the table's indexes and grants. Why, and what are the two fixes?
21. 🟡 For Cassandra table `orders_by_restaurant (PRIMARY KEY ((restaurant_id), order_date, order_id))`, which filters are pushed down: (a) `restaurant_id = 42`, (b) `restaurant_id = 42 AND order_date = '2026-03-01'`, (c) `order_date = '2026-03-01'`, (d) `city = 'Pune'`?

## E. Writing (lesson 10)
22. 🟢 200 shuffle partitions write `partitionBy("order_date")` for 365 dates. Worst-case file count? How do you get one file per date?
23. 🟡 Why is loading a warehouse with JDBC inserts a bad idea at scale? Describe the alternative for Snowflake or Redshift.

## F. Mini project and Project 2 (lessons 11–12)
24. 🟡 In the mini project, why does the orders watermark use `updated_at` instead of `created_at` or `order_id`?
25. 🔴 Implement "make it yours" #3: rebuild gold only for the dates touched by the current run, using `replaceWhere`.
26. 🔴 Write the README results section for your Project 2 using the mini project's numbers as a template.

---

**Next:** [15: Solutions](15-solutions.md)
