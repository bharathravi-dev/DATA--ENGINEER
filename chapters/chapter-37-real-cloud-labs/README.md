# Chapter 37: Real-Cloud Labs

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md) (cloud). Added after the [course gap report](../../COURSE_GAP_REPORT.md) (gap #5: real-cloud lab track).
> Previous: [Chapter 36: AI-Era Data Engineering](../chapter-36-ai-era-data-engineering/README.md) · Next: [Chapter 38: Extra Skills](../chapter-38-extra-skills/README.md)
>
> **Before you start:** Start after Ch 18, with a budget alert set, and do lesson 01 first. `run_local.sh` needs no cloud; the real-cloud steps need your own accounts.

## Why this chapter matters
- Chapters 18 and 31–35 used emulators (moto, Azurite, Pub/Sub and Bigtable emulators, fakesnow, Docker). Emulators teach the APIs. They do not teach IAM errors, quotas, region choices, real bills or what a console looks like at 2 a.m.
- Interviewers can tell. "Have you run this on a real account?" is a common follow-up, and "here is the run history, the bill and the teardown log" is the strongest answer.
- This chapter runs **one** FoodRun pipeline on **five** platforms (AWS, Azure + Fabric, GCP, Databricks Free Edition, Snowflake) for a few dollars in total, with budgets first and teardown last.

## How this chapter is organised
Lesson 01 sets up accounts so that nothing can surprise you on the bill. Lessons 02–06 are one platform each. They all use the same data, the same rules and the same checks, so you can compare them directly. Lesson 07 is about cost: estimating, reading the bill, and the things that bill by the hour. Lesson 08 turns the runs into portfolio evidence and interview stories. The mini project produces one readiness report for all five.

| File | What you'll learn | Time |
|---|---|---|
| [01-before-you-start-accounts-budgets-teardown.md](01-before-you-start-accounts-budgets-teardown.md) ⭐⭐⭐ | Free offers, MFA, no root keys, budgets first, regions, tags, the teardown habit | 1 hr |
| [02-aws-s3-glue-athena-step-functions.md](02-aws-s3-glue-athena-step-functions.md) ⭐⭐⭐ | S3 lake, Glue 5.1 job, Athena with partition projection and Iceberg, Step Functions, optional Redshift Serverless | 2.5 hrs |
| [03-azure-adls-adf-fabric.md](03-azure-adls-adf-fabric.md) ⭐⭐ | ADLS Gen2, Data Factory JSON to Parquet with managed identity, Fabric Warehouse T-SQL on the free trial | 2 hrs |
| [04-gcp-gcs-bigquery-workflows.md](04-gcp-gcs-bigquery-workflows.md) ⭐⭐ | GCS, BigQuery external tables, partitioned/clustered tables, Workflows instead of Composer, dry runs | 2 hrs |
| [05-databricks-free-edition-lakeflow.md](05-databricks-free-edition-lakeflow.md) ⭐⭐⭐ | Free Edition limits, Unity Catalog volumes, Auto Loader, Lakeflow declarative pipeline, bundles | 2 hrs |
| [06-snowflake-trial-dynamic-tables.md](06-snowflake-trial-dynamic-tables.md) ⭐⭐ | Resource monitors, XS warehouse, stages, COPY INTO, dynamic tables and the TARGET_LAG trap | 1.5 hrs |
| [07-cost-estimation-and-reading-the-bill.md](07-cost-estimation-and-reading-the-bill.md) ⭐⭐⭐ | Estimating before you build, the cost of forgetting, minimum billing units, finding the line item | 1 hr |
| [08-proving-it-portfolio-and-interview-stories.md](08-proving-it-portfolio-and-interview-stories.md) ⭐⭐ | Evidence to capture, a portfolio README, turning a broken run into a STAR story | 45 min |
| [09-mini-project-one-pipeline-five-platforms.md](09-mini-project-one-pipeline-five-platforms.md) ⭐⭐⭐ | **Mini project:** readiness report (logic, dialects, guard rails, cost, evidence), then one real run | 3 hrs + cloud time |
| [10-exercises.md](10-exercises.md) | 10 exercises | |
| [11-solutions.md](11-solutions.md) | Solutions (6 checked by code) | |
| [12-interview-questions.md](12-interview-questions.md) | 32 questions + rapid fire | |
| [13-practice-plan-and-checklist.md](13-practice-plan-and-checklist.md) | 2-week plan and checklist | |

## How to use this chapter
1. `cd project && ./run_local.sh` creates a virtualenv, generates the data, checks all five platforms' SQL against a reference answer, runs the Glue job locally, lints IAM, checks guard rails, estimates cost, runs the mini project, the solutions and 28 tests. About a minute after the first install. If `terraform` is installed it also runs `fmt -check` and `validate` on the three modules.
2. Then do the real labs in this order: Databricks Free Edition and BigQuery (free), AWS (cents), Snowflake and Fabric (trials that expire, so one sitting each).
3. Run teardown and the audit at the end of every session. Not at the end of the week.

**What ran for this chapter:** the generator, the reference model, all five dialects transpiled with sqlglot 30.40 and run on DuckDB 2.0, the Glue job on PySpark 4.0.1, the AWS deploy/teardown script on moto 5.2, the AWS Terraform applied on moto server, `terraform validate` for AWS (provider 6.75), Azure (azurerm 5.16) and GCP (google 8.12) with Terraform 1.17.3. **NOT RUN here:** anything on a real cloud account. Prices were read from the providers' pages on 2026-12-16 or are marked as assumptions in [project/tools/prices.yaml](project/tools/prices.yaml).

## Where this connects
| Earlier | Later |
|---|---|
| Ch 18: cloud platforms with emulators | Ch 38: extra skills |
| Ch 19: Terraform, CI | Ch 29: interview playbook (use these runs as stories) |
| Ch 26: FinOps and security NFRs | |
| Ch 31: end-to-end capstone; Ch 32–35: Snowflake, GCP, Azure/Fabric, Flink | |

## Key references
| Resource | Why |
|---|---|
| [AWS Free Tier update (July 2025)](https://aws.amazon.com/about-aws/whats-new/2025/07/aws-free-tier-credits-month-free-plan) | Lesson 01 |
| [Azure free account FAQ](https://azure.microsoft.com/pricing/free-trial-faq/) · [Fabric trial](https://learn.microsoft.com/fabric/fundamentals/fabric-trial) | Lessons 01, 03 |
| [Google Cloud free features and trial](https://docs.cloud.google.com/free) | Lessons 01, 04 |
| [Databricks Free Edition limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations) | Lesson 05 |
| [Snowflake trial accounts](https://docs.snowflake.com/en/user-guide/admin-trial-account) | Lesson 06 |
| [AWS Glue pricing](https://aws.amazon.com/glue/pricing) · [Athena pricing](https://aws.amazon.com/athena/pricing/) · [BigQuery pricing](https://cloud.google.com/bigquery/pricing) | Lesson 07 |
| [AWS Glue 5.1 release](https://aws.amazon.com/about-aws/whats-new/2025/11/aws-glue-5-1) | Lesson 02 |
