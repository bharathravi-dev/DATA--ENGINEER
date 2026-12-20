# 08: Proving It: Portfolio Evidence and Interview Stories

> A real-cloud run is only worth something in an interview if you can show it and talk about it. This lesson is about capturing the right evidence while you run the labs, and turning what went wrong into a good story.

## 1. Capture evidence while you run, not after teardown

Once you tear down, the console is empty. Capture these during the run (the mini project's report has the same checklist):

| Evidence | Where to get it | What it proves |
|---|---|---|
| Budget alert email | your inbox, after the first alert threshold | you set guard rails before spending |
| Deploy summary | `terraform apply` "Apply complete! Resources: N added", `bundle deploy` output | infrastructure as code, not clicking |
| Run history | Step Functions graph view, ADF Monitor, Workflows execution, Lakeflow pipeline graph, dynamic table graph | the pipeline ran end to end, in order |
| Same answer | gold query result next to `results/reference_gold_daily_city.csv` | correctness, not just "it ran" |
| The bill | Cost Explorer / Cost analysis / Billing report / metering view for the lab day | cost awareness, with real numbers |
| Teardown + audit | "audit: 0 FoodRun resources", empty resource group, deleted project | discipline |
| One failure and its fix | your notes | real experience |

Blur account ids and emails in screenshots. Never screenshot keys, SAS tokens or connection strings.

## 2. A portfolio README that reviewers actually read

Put the project in your own GitHub repo (copy `project/`, not this course) with a README shaped like this:

```markdown
# FoodRun: one pipeline, five platforms

One medallion pipeline (raw events → deduplicated orders → daily city metrics) built on
AWS, Azure + Fabric, GCP, Databricks and Snowflake from the same data and rules.
Every platform's SQL is checked against one reference answer before deployment.

| Platform | Stack | Run time | Cost of the run | Evidence |
|---|---|---|---|---|
| AWS | S3, Glue 5.1, Athena Iceberg, Step Functions | <your number> | <your number> | [run](img/aws-run.png), [bill](img/aws-bill.png) |
| ...

## What broke
- <the real failure, the cause, the fix, and the guard you added so it cannot happen again>

## Cost controls
Budgets first, byte caps, timeouts, paused schedules, expiry rules, scripted teardown with audit.
```

Keep the numbers you measured, not the estimates from this course. If a number is an estimate, say so.

## 3. Turning a failure into a STAR story

Chapter 29 covers the STAR format. Real-cloud labs give you real material. Some failures you are likely to hit, with the shape of a good answer:

**IAM AccessDenied on the first Glue run**
- Situation: first run of the Glue job on a fresh account failed in 40 seconds.
- Task: get it running without giving the role broad S3 access.
- Action: read the error (action `s3:GetObject`, resource `code/foodrun_silver_job.py`), added exactly that prefix to the policy, re-ran; added the IAM linter to CI so wildcards cannot sneak in later.
- Result: job ran in N minutes for $X; the role still has no wildcards.

**A Snowflake dynamic table burning credits**
- Situation: resource monitor emailed at 50% on day two.
- Action: `WAREHOUSE_METERING_HISTORY` showed hourly resumes; `DYNAMIC_TABLES()` showed a 1-hour lag on silver; changed it to 1 day and added a nightly task that suspends lab tables.
- Result: credits per day dropped from N to M. Lesson: minimum billing per resume, not query size, drove the cost.

**Late data in the wrong day**
- Situation: Athena gold had different totals from the reference for two days.
- Action: compared counts per `dt` and per placed date; found that 1,811 events arrived a day late; the query grouped by arrival folder.
- Result: grouped by business date, re-ran; added a reconciliation check.

The checker and the reference answer in this project are themselves a good story: "Before deploying, I verified that five dialects give identical results, using sqlglot to transpile each to DuckDB and comparing against a reference. It caught an integer-division bug in the T-SQL version."

## 4. What not to claim
- Do not claim production experience from a lab. Say "I built and ran it on a real account" and show the evidence. That is honest and still rare.
- Do not quote prices you did not check. Say "about $0.03, from the Glue price of $0.44 per DPU-hour".
- Do not show a running Fabric or Composer environment as an achievement. Show that you knew to turn it off.

## Interview angle
- "Tell me about a cloud project you built yourself." Two minutes: what it does, the stack on each platform, how you checked correctness, what it cost, what broke and how you fixed it.
- "What would you change to make it production-grade?" Separate dev/prod accounts or projects, CI that runs `check_sql`, `tf_check` and the IAM lint, remote Terraform state with locking, alerting on pipeline failure, data-quality checks with owners, private networking, and secrets in a secret manager.

## Practice
1. Write your portfolio README now, with placeholders, before you run anything. Fill it in as you go.
2. Write one STAR story from a failure you have already had in this course (any chapter).
3. Practise the two-minute project answer out loud and record it.

---

**Next:** [09: Mini Project: One Pipeline, Five Platforms](09-mini-project-one-pipeline-five-platforms.md)
