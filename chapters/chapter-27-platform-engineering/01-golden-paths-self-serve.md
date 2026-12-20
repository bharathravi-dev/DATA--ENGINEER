# 01 · Internal Data Platforms, Golden Paths and Self-serve Ingestion ⭐⭐

> Lab: [lab_01_golden_path.py](project/labs/lab_01_golden_path.py) · output: [results](project/results/labs/lab_01_golden_path.txt) · code: [platform_kit/](project/platform_kit/)

Up to Ch 26 you built pipelines. An architect at a company with 20 data teams has a different problem: every team building its own ingestion, CI, infra and monitoring is slow, and each copy breaks in its own way. A **data platform** is the product that makes the right way the easy way.

## 1. Platform as a product

| Treat the platform as | That means |
|---|---|
| A **product** | Its users are internal teams. It has a roadmap, docs, versioning, support hours and user research. |
| **Self-serve** | A team gets a new data product without filing a ticket and waiting for the platform team. |
| **Opinionated** | One supported way per job (the *golden path*). Other ways are allowed, but the team owns them. |
| **Measured** | Time to first data product, % of products on the golden path, incidents per product, cost per product. |

A **golden path** (also called a paved road) is a supported, documented, pre-wired way to do a common job: "ingest a database table into the lake", "publish a Gold table". It is a default, not a wall. Teams that go off the path take on the ownership the path would have given them.

## 2. What the golden path generates

In the lab one command creates a full data product:

```
$ python -m platform_kit.cli new --domain orders --name placed-orders --source sqlite ...
  orders.placed-orders/.github/workflows/ci.yml   CI: tests, readiness review, terraform plan, policy gate
  orders.placed-orders/RUNBOOK.md                 owner, SLO, rerun command, escalation
  orders.placed-orders/infra/main.tf              calls the golden-path Terraform module
  orders.placed-orders/ingest.yaml                source + watermark: the team edits this
  orders.placed-orders/product.yaml               descriptor: owner, columns, PII, checks, SLO (Ch 25 lesson 03)
  orders.placed-orders/tests/test_product.py      descriptor, end-to-end, idempotent rerun
  orders.placed-orders/transform.sql              Silver SQL: the team edits this
```

The scaffold passes its own tests on day one. That is the important property: teams start from green, not from a blank folder.

## 3. Self-serve ingestion: config, not code

[engine.py](project/platform_kit/engine.py) reads `ingest.yaml` and handles everything else: reading the source, incremental loads with a watermark, writing Bronze with lineage columns (`_batch_id`, `_ingested_at`, `_source`), running the team's SQL into Silver, and running the descriptor's checks.

```
orders run 1: {'ingested': 2000, 'silver_rows': 2000, 'failures': []}
orders run 2: {'ingested': 517, 'silver_rows': 2500, 'failures': []}
```

Run 2 read only the 517 rows changed since the last watermark (500 new orders and 17 updated ones; the updates moved their timestamps past the watermark). The QUALIFY in the generated SQL keeps the latest version of each order. Teams get incremental loads and idempotency without writing them.

Real platforms do the same with different engines: Databricks Auto Loader or Lakeflow Connect, Fivetran or Airbyte connectors, Azure Data Factory metadata-driven pipelines, dbt for the SQL. The pattern is the same: **teams declare, the platform executes**.

## 4. The production-readiness review, automated

`cli.py ready` checks 11 items before a product may deploy to prod. In the lab a new product passes 9 of 11. The two failures are the parts only the team can write: a description a consumer understands, and a 1.0.0 release. After the team writes them, it passes 11/11.

Turning the review board's checklist into code means every product gets the same review, in seconds, in CI, and humans review only what code can't judge.

## 5. Who wrote what

```
team-specific config + SQL: 11 lines; generated scaffold: 95 lines; platform code: 386 lines
```

The team reviews about 10 lines about **their** data. The rest is maintained once, by the platform team, for every team. That ratio is the business case for a platform team.

## 6. Pitfalls
- **Building the platform before you have 3 users.** Extract the golden path from pipelines that already work; don't design it in advance.
- **A golden path that can't be left.** Allow escape hatches (custom Spark jobs) with clear ownership.
- **Templates that are copied once and drift.** Prefer a versioned library or engine (`platform_kit`) over copy-paste templates, so fixes reach every team.
- **No support model.** A platform without office hours, docs and an on-call is a pile of code.

## Interview angle
"How would you scale a data team from 3 to 30 engineers?" A platform team that builds golden paths (scaffold, config-driven ingestion, shared CI and infra modules, automated readiness review), measures adoption and time-to-first-product, and keeps domain teams owning their data and SQL.

---

**Next:** [02 · Environment Layout: dev / test / prod, Workspaces and Cloud Accounts](02-environments-workspaces-accounts.md)
