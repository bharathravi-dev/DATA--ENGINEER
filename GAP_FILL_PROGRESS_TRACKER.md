# 🧩 Gap-Fill Chapters Progress Tracker (Ch 29–38)

This is your daily checklist for the gap-fill chapters in
[Part H of the roadmap](DATA_ENGINEERING_ROADMAP.md#part-h-gap-fill-chapters-added-after-the-2026-course-audit).
It has one row for each lesson and project run in Chapters 29–38.
Mark what you finished, save, and push. Git then keeps a dated record of every day you studied.

These chapters are **not one level**. Each one fits in next to the level trackers at its own point.
Every chapter below shows a **Start when** line, taken from the roadmap's
[Start Here table](DATA_ENGINEERING_ROADMAP.md#start-here-can-i-start). For example, Ch 35 (Flink) comes after Ch 14,
so you may work in this tracker and [ADVANCED_PROGRESS_TRACKER.md](ADVANCED_PROGRESS_TRACKER.md) in the same week.
Ch 33 and Ch 34 are for the cloud you pick in Ch 18. Delete the section of the one you skip, so your total can still reach 100%.

The level trackers are [Beginner](BEGINNER_PROGRESS_TRACKER.md) (Ch 0–5),
[Intermediate](INTERMEDIATE_PROGRESS_TRACKER.md) (Ch 6–12), [Advanced](ADVANCED_PROGRESS_TRACKER.md) (Ch 13–24)
and [Architect](ARCHITECT_PROGRESS_TRACKER.md) (Ch 25–28).

## How to use it every day

1. **Mark your work.** Find the row for each thing you worked on today. In its **Status** cell, type
   `done` if you finished it, or `doing` if you started it. You do not need to type the emoji or the date.
2. **Save the file.**
3. **Run one command** from the repo root:

   ```bash
   python3 tools/progress.py --level gapfill --log "Ch 30 lessons 1-2" --hours 1 --push
   ```

   This command:
   - turns `done` and `doing` into ✅ and 🟡;
   - fills today's date on every row you just marked done;
   - updates the summary and streak below;
   - adds today's line to the Daily log;
   - commits only this file as `progress (gapfill): YYYY-MM-DD (...)` and pushes it to GitHub.

   Leave out `--push` to check the result before you commit. Use `--date 2026-12-16` to log a day you missed.
   If you studied a level chapter and a gap-fill chapter on the same day, run the command once for each tracker.

**Without the script:** type `✅ done` and the date (`YYYY-MM-DD`) yourself, add a Daily log row, then run
`git add GAP_FILL_PROGRESS_TRACKER.md && git commit -m "progress (gapfill): YYYY-MM-DD" && git push`.

**To see your history:** run `git log --oneline -- GAP_FILL_PROGRESS_TRACKER.md`.
There is one commit for each day you studied.

**Status values:** ⬜ todo · 🟡 doing · ✅ done

**Row IDs:** `30.05` is Ch 30 lesson 5. `RUN` rows run the chapter's project script, which also runs its tests.
Ch 31 has one row per step of its stack (`UP`, `RUN`, `DRILL`, `CI`, `DOWN`).
In Ch 37, `BUD` is the budget and teardown setup, and `AWS`, `AZ`, `GCP`, `DBX` and `SF` are the optional real-cloud runs.
If you decide not to do a real-cloud row, delete it, for the same reason.

## Progress summary

<!-- summary:start -->
| Chapter | Done | Doing | Total | Progress |
|---|---|---|---|---|
| [Ch 29: Interview Playbook (Product Analytics SQL, Loops, Take-Homes, Offers)](#ch-29-interview-playbook-product-analytics-sql-loops-take-homes-offers) | 0 | 0 | 20 | ░░░░░░░░░░ 0% |
| [Ch 30: BI, Reporting & Dashboards](#ch-30-bi-reporting--dashboards) | 0 | 0 | 18 | ░░░░░░░░░░ 0% |
| [Ch 31: End-to-end Capstone: the FoodRun Orders Platform](#ch-31-end-to-end-capstone-the-foodrun-orders-platform) | 0 | 0 | 23 | ░░░░░░░░░░ 0% |
| [Ch 32: Snowflake for Data Engineers](#ch-32-snowflake-for-data-engineers) | 0 | 0 | 18 | ░░░░░░░░░░ 0% |
| [Ch 33: Google Cloud (GCP) Deep Dive](#ch-33-google-cloud-gcp-deep-dive) | 0 | 0 | 19 | ░░░░░░░░░░ 0% |
| [Ch 34: Azure & Microsoft Fabric Deep Dive](#ch-34-azure--microsoft-fabric-deep-dive) | 0 | 0 | 18 | ░░░░░░░░░░ 0% |
| [Ch 35: Apache Flink & Managed Streaming](#ch-35-apache-flink--managed-streaming) | 0 | 0 | 16 | ░░░░░░░░░░ 0% |
| [Ch 36: AI-Era Data Engineering](#ch-36-ai-era-data-engineering) | 0 | 0 | 15 | ░░░░░░░░░░ 0% |
| [Ch 37: Real-Cloud Labs](#ch-37-real-cloud-labs) | 0 | 0 | 20 | ░░░░░░░░░░ 0% |
| [Ch 38: Extra Skills](#ch-38-extra-skills) | 0 | 0 | 12 | ░░░░░░░░░░ 0% |
| **All Gap-fill** | **0** | **0** | **179** | **░░░░░░░░░░ 0%** |

Last updated: **2026-12-17** · Days logged: **0** · Current streak: **0 day(s)** · Finished today: **0**
<!-- summary:end -->

## Proof of work

These are the things you can show an employer once the gap-fill chapters are done.
Tick each box (`[x]`) when it is true.

- [ ] **The Ch 31 capstone on GitHub**, with a README and the talk from [lesson 14: presenting the capstone](chapters/chapter-31-end-to-end-capstone/14-presenting-the-capstone.md). Link: _add it here_
- [ ] **A full mock interview loop done** ([Ch 29 lesson 15](chapters/chapter-29-interview-playbook/15-mini-project-full-mock-loop.md)). Date and notes: _add it here_
- [ ] **One real-cloud run with cost and teardown evidence** ([Ch 37 lesson 08: proving it](chapters/chapter-37-real-cloud-labs/08-proving-it-portfolio-and-interview-stories.md)). Link: _add it here_
- [ ] Optional: **Google Cloud Professional Data Engineer** (mapped in [Ch 33](chapters/chapter-33-gcp-deep-dive/README.md)) or **DP-700** (mapped in [Ch 34 lesson 12](chapters/chapter-34-azure-fabric-deep-dive/12-dp-700-exam-map.md)). Check the current name and exam code before booking. Date: _add it here_

Also worth doing: each chapter's exercises **without looking at the solutions**.

- [ ] [Ch 29 Interview Playbook exercises](chapters/chapter-29-interview-playbook/16-exercises.md)
- [ ] [Ch 30 BI, Reporting & Dashboards exercises](chapters/chapter-30-bi-reporting-dashboards/14-exercises.md)
- [ ] [Ch 31 End-to-end Capstone: the FoodRun Orders Platform exercises](chapters/chapter-31-end-to-end-capstone/15-exercises.md)
- [ ] [Ch 32 Snowflake for Data Engineers exercises](chapters/chapter-32-snowflake/14-exercises.md)
- [ ] [Ch 33 Google Cloud (GCP) Deep Dive exercises](chapters/chapter-33-gcp-deep-dive/15-exercises.md)
- [ ] [Ch 34 Azure & Microsoft Fabric Deep Dive exercises](chapters/chapter-34-azure-fabric-deep-dive/14-exercises.md)
- [ ] [Ch 35 Apache Flink & Managed Streaming exercises](chapters/chapter-35-flink-managed-streaming/12-exercises.md)
- [ ] [Ch 36 AI-Era Data Engineering exercises](chapters/chapter-36-ai-era-data-engineering/11-exercises.md)
- [ ] [Ch 37 Real-Cloud Labs exercises](chapters/chapter-37-real-cloud-labs/10-exercises.md)
- [ ] [Ch 38 Extra Skills exercises](chapters/chapter-38-extra-skills/08-exercises.md)

## Daily log

The newest day is at the top. `tools/progress.py --log` fills this in for you.

<!-- log:start -->
| Date | Hours | What I did | Items finished |
|---|---|---|---|
<!-- log:end -->

---

# Chapter checklists

## Ch 29: Interview Playbook (Product Analytics SQL, Loops, Take-Homes, Offers)

> Open: [chapters/chapter-29-interview-playbook/](chapters/chapter-29-interview-playbook/README.md) · **Start when:** before your interviews · Labs need: `pip install -r requirements.txt` (DuckDB, pandas, PySpark, pytest); PySpark needs Java 17 or newer. No Docker or cloud account

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 29.01 | [How Data Engineering Interview Loops Work](chapters/chapter-29-interview-playbook/01-how-de-interview-loops-work.md) | ⬜ todo |  |  |
| 29.02 | [Levels and What Each One Is Expected to Show](chapters/chapter-29-interview-playbook/02-levels-and-expectations.md) | ⬜ todo |  |  |
| 29.03 | [Product and Big-Tech Company Loops](chapters/chapter-29-interview-playbook/03-product-company-loops.md) | ⬜ todo |  |  |
| 29.04 | [IT Services, Consulting and GCC Loops](chapters/chapter-29-interview-playbook/04-services-and-gcc-loops.md) | ⬜ todo |  |  |
| 29.05 | [Product-Analytics SQL (DAU, Retention, Funnels, Cohorts, A/B)](chapters/chapter-29-interview-playbook/05-product-analytics-sql.md) | ⬜ todo |  |  |
| 29.06 | [Metric Diagnosis ("Orders Dropped 12%: Why?")](chapters/chapter-29-interview-playbook/06-metric-diagnosis.md) | ⬜ todo |  |  |
| 29.07 | [PySpark Live Coding](chapters/chapter-29-interview-playbook/07-pyspark-live-coding.md) | ⬜ todo |  |  |
| 29.08 | [Take-Home Assignments](chapters/chapter-29-interview-playbook/08-take-home-assignments.md) | ⬜ todo |  |  |
| 29.09 | [AI-Assisted Interview Rounds](chapters/chapter-29-interview-playbook/09-ai-assisted-rounds.md) | ⬜ todo |  |  |
| 29.10 | [Resume, LinkedIn and the Recruiter Screen](chapters/chapter-29-interview-playbook/10-resume-linkedin-recruiter-screen.md) | ⬜ todo |  |  |
| 29.11 | [Revision Cheat Sheets (the Night Before)](chapters/chapter-29-interview-playbook/11-revision-cheat-sheets.md) | ⬜ todo |  |  |
| 29.12 | [Master Question Index](chapters/chapter-29-interview-playbook/12-master-question-index.md) | ⬜ todo |  |  |
| 29.13 | [Revision Plans: 30, 14 and 7 Days](chapters/chapter-29-interview-playbook/13-revision-plans.md) | ⬜ todo |  |  |
| 29.14 | [Offers and Negotiation](chapters/chapter-29-interview-playbook/14-offers-and-negotiation.md) | ⬜ todo |  |  |
| 29.15 | [Mini Project: A Full Mock Loop](chapters/chapter-29-interview-playbook/15-mini-project-full-mock-loop.md) | ⬜ todo |  |  |
| 29.16 | [Exercises](chapters/chapter-29-interview-playbook/16-exercises.md) | ⬜ todo |  |  |
| 29.17 | [Solutions](chapters/chapter-29-interview-playbook/17-solutions.md) | ⬜ todo |  |  |
| 29.18 | [Interview Questions](chapters/chapter-29-interview-playbook/18-interview-questions.md) | ⬜ todo |  |  |
| 29.19 | [Practice Plan and Checklist](chapters/chapter-29-interview-playbook/19-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 29.RUN | Run the labs, mini project and tests: [project/run_local.sh](chapters/chapter-29-interview-playbook/project/run_local.sh) · tests in [project/tests/](chapters/chapter-29-interview-playbook/project/tests/) | ⬜ todo |  |  |

## Ch 30: BI, Reporting & Dashboards

> Open: [chapters/chapter-30-bi-reporting-dashboards/](chapters/chapter-30-bi-reporting-dashboards/README.md) · **Start when:** after Ch 17 · Labs need: `pip install -r requirements.txt`; everything runs locally on DuckDB (pandas, PyYAML, openpyxl, matplotlib, Streamlit). No cloud account or BI licence

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 30.01 | [Where BI Fits, and the Tool Landscape](chapters/chapter-30-bi-reporting-dashboards/01-where-bi-fits.md) | ⬜ todo |  |  |
| 30.02 | [KPI and Metric Design](chapters/chapter-30-bi-reporting-dashboards/02-kpi-and-metric-design.md) | ⬜ todo |  |  |
| 30.03 | [Modeling for BI: Star Schemas, Date Dimensions and Rollups](chapters/chapter-30-bi-reporting-dashboards/03-modeling-for-bi.md) | ⬜ todo |  |  |
| 30.04 | [The Semantic Layer: Define a Metric Once](chapters/chapter-30-bi-reporting-dashboards/04-semantic-layer.md) | ⬜ todo |  |  |
| 30.05 | [Power BI for Data Engineers](chapters/chapter-30-bi-reporting-dashboards/05-power-bi-for-data-engineers.md) | ⬜ todo |  |  |
| 30.06 | [Tableau and Looker for Data Engineers](chapters/chapter-30-bi-reporting-dashboards/06-tableau-and-looker.md) | ⬜ todo |  |  |
| 30.07 | [Open-Source, Code-First and Platform-Native BI](chapters/chapter-30-bi-reporting-dashboards/07-open-source-and-platform-bi.md) | ⬜ todo |  |  |
| 30.08 | [Dashboard Design That People Can Read](chapters/chapter-30-bi-reporting-dashboards/08-dashboard-design.md) | ⬜ todo |  |  |
| 30.09 | [Dashboard Performance](chapters/chapter-30-bi-reporting-dashboards/09-dashboard-performance.md) | ⬜ todo |  |  |
| 30.10 | [Testing Dashboard Numbers](chapters/chapter-30-bi-reporting-dashboards/10-testing-dashboard-numbers.md) | ⬜ todo |  |  |
| 30.11 | [Scheduled Reports and Delivery](chapters/chapter-30-bi-reporting-dashboards/11-scheduled-reports-and-delivery.md) | ⬜ todo |  |  |
| 30.12 | [Security, RLS, Governance and Embedded Analytics](chapters/chapter-30-bi-reporting-dashboards/12-security-rls-governance-embedded.md) | ⬜ todo |  |  |
| 30.13 | [Mini Project: FoodRun Executive Dashboard](chapters/chapter-30-bi-reporting-dashboards/13-mini-project-foodrun-exec-dashboard.md) | ⬜ todo |  |  |
| 30.14 | [Exercises](chapters/chapter-30-bi-reporting-dashboards/14-exercises.md) | ⬜ todo |  |  |
| 30.15 | [Solutions](chapters/chapter-30-bi-reporting-dashboards/15-solutions.md) | ⬜ todo |  |  |
| 30.16 | [Interview Questions](chapters/chapter-30-bi-reporting-dashboards/16-interview-questions.md) | ⬜ todo |  |  |
| 30.17 | [Practice Plan and Checklist](chapters/chapter-30-bi-reporting-dashboards/17-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 30.RUN | Run the labs, mini project and tests: [project/run_local.sh](chapters/chapter-30-bi-reporting-dashboards/project/run_local.sh) · tests in [project/tests/](chapters/chapter-30-bi-reporting-dashboards/project/tests/) | ⬜ todo |  |  |

## Ch 31: End-to-end Capstone: the FoodRun Orders Platform

> Open: [chapters/chapter-31-end-to-end-capstone/](chapters/chapter-31-end-to-end-capstone/README.md) · **Start when:** after Ch 20 · Labs need: `pip install -r requirements.txt`, Java 17+ for Spark and Docker for the stack (Postgres, Kafka, Kafka Connect with Debezium). The first run downloads the Debezium plugin and Spark jars; the 7-day demo takes about 10 minutes

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 31.01 | [The Capstone Brief and Architecture](chapters/chapter-31-end-to-end-capstone/01-capstone-brief-and-architecture.md) | ⬜ todo |  |  |
| 31.02 | [The Local Stack (Docker Compose)](chapters/chapter-31-end-to-end-capstone/02-local-stack-docker-compose.md) | ⬜ todo |  |  |
| 31.03 | [Sources and Change Data Capture](chapters/chapter-31-end-to-end-capstone/03-sources-and-cdc.md) | ⬜ todo |  |  |
| 31.04 | [Bronze: Streaming Kafka into Delta](chapters/chapter-31-end-to-end-capstone/04-bronze-streaming-ingestion.md) | ⬜ todo |  |  |
| 31.05 | [Ingesting a REST API](chapters/chapter-31-end-to-end-capstone/05-api-ingestion.md) | ⬜ todo |  |  |
| 31.06 | [Silver: CDC to Current State, SCD2, Dedupe and Quarantine](chapters/chapter-31-end-to-end-capstone/06-silver-cdc-merge-scd2.md) | ⬜ todo |  |  |
| 31.07 | [The Warehouse with dbt](chapters/chapter-31-end-to-end-capstone/07-warehouse-with-dbt.md) | ⬜ todo |  |  |
| 31.08 | [Data Quality Gates](chapters/chapter-31-end-to-end-capstone/08-data-quality-gates.md) | ⬜ todo |  |  |
| 31.09 | [Orchestration with Airflow](chapters/chapter-31-end-to-end-capstone/09-orchestration-airflow.md) | ⬜ todo |  |  |
| 31.10 | [Serving: the Operations Dashboard](chapters/chapter-31-end-to-end-capstone/10-serving-ops-dashboard.md) | ⬜ todo |  |  |
| 31.11 | [Testing and CI/CD](chapters/chapter-31-end-to-end-capstone/11-testing-and-ci-cd.md) | ⬜ todo |  |  |
| 31.12 | [Observability and Failure Drills](chapters/chapter-31-end-to-end-capstone/12-observability-and-failure-drills.md) | ⬜ todo |  |  |
| 31.13 | [Taking It to the Cloud](chapters/chapter-31-end-to-end-capstone/13-taking-it-to-the-cloud.md) | ⬜ todo |  |  |
| 31.14 | [Presenting the Capstone (Resume, Story, Demo)](chapters/chapter-31-end-to-end-capstone/14-presenting-the-capstone.md) | ⬜ todo |  |  |
| 31.15 | [Exercises (Extend the Platform)](chapters/chapter-31-end-to-end-capstone/15-exercises.md) | ⬜ todo |  |  |
| 31.16 | [Solutions](chapters/chapter-31-end-to-end-capstone/16-solutions.md) | ⬜ todo |  |  |
| 31.17 | [Interview Questions](chapters/chapter-31-end-to-end-capstone/17-interview-questions.md) | ⬜ todo |  |  |
| 31.18 | [Practice Plan and Checklist](chapters/chapter-31-end-to-end-capstone/18-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 31.UP | Start the stack: [project/infra/up.sh](chapters/chapter-31-end-to-end-capstone/project/infra/up.sh) (Postgres, Kafka, Kafka Connect, Debezium connector) | ⬜ todo |  |  |
| 31.RUN | Run 7 business days and the e2e tests: `./run_demo.sh 7` ([project/run_demo.sh](chapters/chapter-31-end-to-end-capstone/project/run_demo.sh)), then open `results/foodrun_ops_dashboard.html` | ⬜ todo |  |  |
| 31.DRILL | Failure drills: `python ops/drills.py replay`, `cdc-outage` and `api-outage` ([project/ops/drills.py](chapters/chapter-31-end-to-end-capstone/project/ops/drills.py)) | ⬜ todo |  |  |
| 31.CI | CI checks pass: [project/ci/run_ci.sh](chapters/chapter-31-end-to-end-capstone/project/ci/run_ci.sh) (lint, unit tests, dbt parse, DAG import) | ⬜ todo |  |  |
| 31.DOWN | Stop the stack and delete its data: [project/infra/down.sh](chapters/chapter-31-end-to-end-capstone/project/infra/down.sh) | ⬜ todo |  |  |

## Ch 32: Snowflake for Data Engineers

> Open: [chapters/chapter-32-snowflake/](chapters/chapter-32-snowflake/README.md) · **Start when:** with Ch 17 · Labs need: `pip install -r requirements.txt`; fakesnow and Snowpark local testing, so no Snowflake account. The `snowflake_sql/` folder is for an optional 30-day trial

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 32.01 | [Snowflake Architecture](chapters/chapter-32-snowflake/01-snowflake-architecture.md) | ⬜ todo |  |  |
| 32.02 | [Loading Data: Stages, COPY INTO, Snowpipe, Streaming](chapters/chapter-32-snowflake/02-loading-data.md) | ⬜ todo |  |  |
| 32.03 | [Semi-Structured Data: VARIANT and FLATTEN](chapters/chapter-32-snowflake/03-semi-structured-data.md) | ⬜ todo |  |  |
| 32.04 | [Transformations: QUALIFY, MERGE and SCD2](chapters/chapter-32-snowflake/04-transformations-merge-qualify-scd2.md) | ⬜ todo |  |  |
| 32.05 | [Streams, Tasks and Dynamic Tables](chapters/chapter-32-snowflake/05-streams-tasks-dynamic-tables.md) | ⬜ todo |  |  |
| 32.06 | [Performance: Pruning, Clustering, Caches and Warehouse Sizing](chapters/chapter-32-snowflake/06-performance-and-pruning.md) | ⬜ todo |  |  |
| 32.07 | [Cost and FinOps](chapters/chapter-32-snowflake/07-cost-and-finops.md) | ⬜ todo |  |  |
| 32.08 | [Security, RBAC and Governance](chapters/chapter-32-snowflake/08-security-rbac-governance.md) | ⬜ todo |  |  |
| 32.09 | [Time Travel, Cloning and Data Sharing](chapters/chapter-32-snowflake/09-time-travel-cloning-sharing.md) | ⬜ todo |  |  |
| 32.10 | [Snowpark: Python (and Java/Scala) Inside Snowflake](chapters/chapter-32-snowflake/10-snowpark.md) | ⬜ todo |  |  |
| 32.11 | [AI, Iceberg and Newer Features (2025–2026)](chapters/chapter-32-snowflake/11-ai-iceberg-and-2026-features.md) | ⬜ todo |  |  |
| 32.12 | [Snowflake vs Databricks vs BigQuery (and Redshift, Fabric)](chapters/chapter-32-snowflake/12-snowflake-vs-databricks-vs-bigquery.md) | ⬜ todo |  |  |
| 32.13 | [Mini Project: FoodRun Orders on Snowflake](chapters/chapter-32-snowflake/13-mini-project-foodrun-on-snowflake.md) | ⬜ todo |  |  |
| 32.14 | [Exercises](chapters/chapter-32-snowflake/14-exercises.md) | ⬜ todo |  |  |
| 32.15 | [Solutions](chapters/chapter-32-snowflake/15-solutions.md) | ⬜ todo |  |  |
| 32.16 | [Interview Questions](chapters/chapter-32-snowflake/16-interview-questions.md) | ⬜ todo |  |  |
| 32.17 | [Practice Plan and Checklist](chapters/chapter-32-snowflake/17-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 32.RUN | Run the labs, mini project and tests: [project/run_local.sh](chapters/chapter-32-snowflake/project/run_local.sh) · tests in [project/tests/](chapters/chapter-32-snowflake/project/tests/) | ⬜ todo |  |  |

## Ch 33: Google Cloud (GCP) Deep Dive

> Open: [chapters/chapter-33-gcp-deep-dive/](chapters/chapter-33-gcp-deep-dive/README.md) · **Start when:** if you pick GCP in Ch 18 · Labs need: Python 3.11 to 3.13 and Docker (Pub/Sub and Bigtable emulators). The first Beam run may download the Prism runner. No GCP account

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 33.01 | [Google Cloud for Data Engineers](chapters/chapter-33-gcp-deep-dive/01-gcp-for-data-engineers.md) | ⬜ todo |  |  |
| 33.02 | [Cloud Storage: the Landing Zone](chapters/chapter-33-gcp-deep-dive/02-cloud-storage.md) | ⬜ todo |  |  |
| 33.03 | [BigQuery Architecture](chapters/chapter-33-gcp-deep-dive/03-bigquery-architecture.md) | ⬜ todo |  |  |
| 33.04 | [BigQuery SQL: Nested Data, QUALIFY and MERGE](chapters/chapter-33-gcp-deep-dive/04-bigquery-sql-nested-data.md) | ⬜ todo |  |  |
| 33.05 | [BigQuery Performance and Cost](chapters/chapter-33-gcp-deep-dive/05-bigquery-performance-and-cost.md) | ⬜ todo |  |  |
| 33.06 | [Getting Data into BigQuery](chapters/chapter-33-gcp-deep-dive/06-loading-and-streaming-into-bigquery.md) | ⬜ todo |  |  |
| 33.07 | [Pub/Sub](chapters/chapter-33-gcp-deep-dive/07-pubsub.md) | ⬜ todo |  |  |
| 33.08 | [Dataflow and Apache Beam](chapters/chapter-33-gcp-deep-dive/08-dataflow-and-apache-beam.md) | ⬜ todo |  |  |
| 33.09 | [Dataproc, Serverless Spark, Datastream and Kafka](chapters/chapter-33-gcp-deep-dive/09-dataproc-spark-and-cdc.md) | ⬜ todo |  |  |
| 33.10 | [Orchestration and Transformations: Composer, Workflows, Dataform](chapters/chapter-33-gcp-deep-dive/10-orchestration-composer-workflows-dataform.md) | ⬜ todo |  |  |
| 33.11 | [Governance and Security on GCP](chapters/chapter-33-gcp-deep-dive/11-governance-and-security.md) | ⬜ todo |  |  |
| 33.12 | [Operational Stores: Bigtable, Spanner, Firestore, AlloyDB](chapters/chapter-33-gcp-deep-dive/12-operational-stores-bigtable-spanner.md) | ⬜ todo |  |  |
| 33.13 | [BigQuery ML, Gemini and Newer GCP Data Features (2025–2026)](chapters/chapter-33-gcp-deep-dive/13-ai-and-2026-features.md) | ⬜ todo |  |  |
| 33.14 | [Mini Project: FoodRun Order Events on GCP](chapters/chapter-33-gcp-deep-dive/14-mini-project-foodrun-on-gcp.md) | ⬜ todo |  |  |
| 33.15 | [Exercises](chapters/chapter-33-gcp-deep-dive/15-exercises.md) | ⬜ todo |  |  |
| 33.16 | [Solutions](chapters/chapter-33-gcp-deep-dive/16-solutions.md) | ⬜ todo |  |  |
| 33.17 | [Interview Questions](chapters/chapter-33-gcp-deep-dive/17-interview-questions.md) | ⬜ todo |  |  |
| 33.18 | [Practice Plan and Checklist](chapters/chapter-33-gcp-deep-dive/18-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 33.RUN | Run the labs, mini project and tests: [project/run_local.sh](chapters/chapter-33-gcp-deep-dive/project/run_local.sh) (it starts the emulators itself; stop them with `./emulators.sh down`) · tests in [project/tests/](chapters/chapter-33-gcp-deep-dive/project/tests/) | ⬜ todo |  |  |

## Ch 34: Azure & Microsoft Fabric Deep Dive

> Open: [chapters/chapter-34-azure-fabric-deep-dive/](chapters/chapter-34-azure-fabric-deep-dive/README.md) · **Start when:** if you pick Azure in Ch 18 · Labs need: Python 3.11 to 3.13, Docker (Azurite, Event Hubs, Kusto and SQL Server emulators) and Java 17+ for the Spark labs; about 4 to 5 minutes. No Azure account

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 34.01 | [Azure and Fabric for Data Engineers](chapters/chapter-34-azure-fabric-deep-dive/01-azure-and-fabric-for-data-engineers.md) | ⬜ todo |  |  |
| 34.02 | [ADLS Gen2 and OneLake Storage](chapters/chapter-34-azure-fabric-deep-dive/02-adls-onelake-storage.md) | ⬜ todo |  |  |
| 34.03 | [Event Hubs and Streaming Ingestion](chapters/chapter-34-azure-fabric-deep-dive/03-event-hubs-and-streaming-ingestion.md) | ⬜ todo |  |  |
| 34.04 | [Fabric Lakehouse with Spark and Delta](chapters/chapter-34-azure-fabric-deep-dive/04-fabric-lakehouse-spark-delta.md) | ⬜ todo |  |  |
| 34.05 | [Pipelines, Dataflows and Incremental Loads](chapters/chapter-34-azure-fabric-deep-dive/05-pipelines-dataflows-incremental-loads.md) | ⬜ todo |  |  |
| 34.06 | [Fabric Warehouse and T-SQL](chapters/chapter-34-azure-fabric-deep-dive/06-fabric-warehouse-tsql.md) | ⬜ todo |  |  |
| 34.07 | [Real-Time Intelligence with KQL](chapters/chapter-34-azure-fabric-deep-dive/07-real-time-intelligence-kql.md) | ⬜ todo |  |  |
| 34.08 | [Power BI, Direct Lake and Semantic Models](chapters/chapter-34-azure-fabric-deep-dive/08-power-bi-direct-lake-semantic-models.md) | ⬜ todo |  |  |
| 34.09 | [Security and Governance in Fabric and Azure](chapters/chapter-34-azure-fabric-deep-dive/09-security-governance-purview.md) | ⬜ todo |  |  |
| 34.10 | [Lifecycle, CI/CD and Monitoring](chapters/chapter-34-azure-fabric-deep-dive/10-lifecycle-cicd-monitoring.md) | ⬜ todo |  |  |
| 34.11 | [Azure Databricks, Synapse and ADF in the Fabric Era](chapters/chapter-34-azure-fabric-deep-dive/11-azure-databricks-synapse-adf.md) | ⬜ todo |  |  |
| 34.12 | [DP-700 Exam Map](chapters/chapter-34-azure-fabric-deep-dive/12-dp-700-exam-map.md) | ⬜ todo |  |  |
| 34.13 | [Mini Project: FoodRun on Fabric](chapters/chapter-34-azure-fabric-deep-dive/13-mini-project-foodrun-on-fabric.md) | ⬜ todo |  |  |
| 34.14 | [Exercises](chapters/chapter-34-azure-fabric-deep-dive/14-exercises.md) | ⬜ todo |  |  |
| 34.15 | [Solutions](chapters/chapter-34-azure-fabric-deep-dive/15-solutions.md) | ⬜ todo |  |  |
| 34.16 | [Interview Questions](chapters/chapter-34-azure-fabric-deep-dive/16-interview-questions.md) | ⬜ todo |  |  |
| 34.17 | [Practice Plan and Checklist](chapters/chapter-34-azure-fabric-deep-dive/17-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 34.18 | [Fabric Runtime 2.0 and Materialized Lake Views](chapters/chapter-34-azure-fabric-deep-dive/18-fabric-runtime-2-and-materialized-lake-views.md) | ⬜ todo |  |  |
| 34.RUN | Run the labs, mini project and tests: [project/run_local.sh](chapters/chapter-34-azure-fabric-deep-dive/project/run_local.sh) · tests in [project/tests/](chapters/chapter-34-azure-fabric-deep-dive/project/tests/) | ⬜ todo |  |  |

## Ch 35: Apache Flink & Managed Streaming

> Open: [chapters/chapter-35-flink-managed-streaming/](chapters/chapter-35-flink-managed-streaming/README.md) · **Start when:** after Ch 14 · Labs need: Python 3.9 to 3.12 (PyFlink does not support 3.13 yet), Docker and Java 17 or 21 (Flink cluster, Kafka, Postgres)

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 35.01 | [Why Flink, and How It Runs](chapters/chapter-35-flink-managed-streaming/01-why-flink-and-architecture.md) | ⬜ todo |  |  |
| 35.02 | [The DataStream API](chapters/chapter-35-flink-managed-streaming/02-datastream-api.md) | ⬜ todo |  |  |
| 35.03 | [Event Time, Watermarks and Windows](chapters/chapter-35-flink-managed-streaming/03-time-watermarks-windows.md) | ⬜ todo |  |  |
| 35.04 | [Keyed State and Timers](chapters/chapter-35-flink-managed-streaming/04-state-and-timers.md) | ⬜ todo |  |  |
| 35.05 | [Checkpoints, Savepoints and Exactly-Once](chapters/chapter-35-flink-managed-streaming/05-checkpoints-savepoints-exactly-once.md) | ⬜ todo |  |  |
| 35.06 | [Flink SQL: Changelogs, Deduplication and Streaming Joins](chapters/chapter-35-flink-managed-streaming/06-flink-sql-changelogs-joins.md) | ⬜ todo |  |  |
| 35.07 | [CDC and the Streaming Lakehouse](chapters/chapter-35-flink-managed-streaming/07-cdc-and-streaming-lakehouse.md) | ⬜ todo |  |  |
| 35.08 | [Running Flink in Production](chapters/chapter-35-flink-managed-streaming/08-operations-and-tuning.md) | ⬜ todo |  |  |
| 35.09 | [Managed Streaming Services](chapters/chapter-35-flink-managed-streaming/09-managed-streaming-services.md) | ⬜ todo |  |  |
| 35.10 | [Choosing a Stream Processor (and Flink for AI)](chapters/chapter-35-flink-managed-streaming/10-choosing-a-stream-processor.md) | ⬜ todo |  |  |
| 35.11 | [Mini Project: FoodRun Live Operations](chapters/chapter-35-flink-managed-streaming/11-mini-project-foodrun-live-ops.md) | ⬜ todo |  |  |
| 35.12 | [Exercises](chapters/chapter-35-flink-managed-streaming/12-exercises.md) | ⬜ todo |  |  |
| 35.13 | [Solutions](chapters/chapter-35-flink-managed-streaming/13-solutions.md) | ⬜ todo |  |  |
| 35.14 | [Interview Questions](chapters/chapter-35-flink-managed-streaming/14-interview-questions.md) | ⬜ todo |  |  |
| 35.15 | [Practice Plan and Checklist](chapters/chapter-35-flink-managed-streaming/15-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 35.RUN | Run the labs, mini project and tests: [project/run_local.sh](chapters/chapter-35-flink-managed-streaming/project/run_local.sh) · tests in [project/tests/](chapters/chapter-35-flink-managed-streaming/project/tests/) | ⬜ todo |  |  |

## Ch 36: AI-Era Data Engineering

> Open: [chapters/chapter-36-ai-era-data-engineering/](chapters/chapter-36-ai-era-data-engineering/README.md) · **Start when:** after Ch 21 · Labs need: Python 3.10 or newer; everything runs locally with no API key, in about a minute

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 36.01 | [The AI-Era Data Engineering Map](chapters/chapter-36-ai-era-data-engineering/01-ai-era-data-engineering-map.md) | ⬜ todo |  |  |
| 36.02 | [LLM Calls Inside Pipelines](chapters/chapter-36-ai-era-data-engineering/02-llm-calls-inside-pipelines.md) | ⬜ todo |  |  |
| 36.03 | [Evaluating LLM Outputs](chapters/chapter-36-ai-era-data-engineering/03-evaluating-llm-outputs.md) | ⬜ todo |  |  |
| 36.04 | [AI Functions in Warehouse SQL](chapters/chapter-36-ai-era-data-engineering/04-ai-sql-functions-in-warehouses.md) | ⬜ todo |  |  |
| 36.05 | [Text-to-SQL and Semantic Layers](chapters/chapter-36-ai-era-data-engineering/05-text-to-sql-and-semantic-layers.md) | ⬜ todo |  |  |
| 36.06 | [MCP Servers Over Your Data](chapters/chapter-36-ai-era-data-engineering/06-mcp-servers-over-data.md) | ⬜ todo |  |  |
| 36.07 | [AI Gateways and Governance](chapters/chapter-36-ai-era-data-engineering/07-ai-gateways-and-governance.md) | ⬜ todo |  |  |
| 36.08 | [Using AI Coding Assistants Safely](chapters/chapter-36-ai-era-data-engineering/08-ai-coding-assistants-safely.md) | ⬜ todo |  |  |
| 36.09 | [Agent-Ready Data Platforms](chapters/chapter-36-ai-era-data-engineering/09-agent-ready-data-platforms.md) | ⬜ todo |  |  |
| 36.10 | [Mini Project: FoodRun Review Insights](chapters/chapter-36-ai-era-data-engineering/10-mini-project-foodrun-review-insights.md) | ⬜ todo |  |  |
| 36.11 | [Exercises](chapters/chapter-36-ai-era-data-engineering/11-exercises.md) | ⬜ todo |  |  |
| 36.12 | [Solutions](chapters/chapter-36-ai-era-data-engineering/12-solutions.md) | ⬜ todo |  |  |
| 36.13 | [Interview Questions](chapters/chapter-36-ai-era-data-engineering/13-interview-questions.md) | ⬜ todo |  |  |
| 36.14 | [Practice Plan and Checklist](chapters/chapter-36-ai-era-data-engineering/14-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 36.RUN | Run the labs, mini project and tests: [project/run_local.sh](chapters/chapter-36-ai-era-data-engineering/project/run_local.sh) · tests in [project/tests/](chapters/chapter-36-ai-era-data-engineering/project/tests/) | ⬜ todo |  |  |

## Ch 37: Real-Cloud Labs

> Open: [chapters/chapter-37-real-cloud-labs/](chapters/chapter-37-real-cloud-labs/README.md) · **Start when:** after Ch 18, with a budget set · Labs need: `run_local.sh` needs no cloud account (DuckDB, sqlglot, PySpark, moto) and takes about a minute. The real-cloud rows need accounts on AWS, Azure, GCP, Databricks Free Edition and a Snowflake trial: do lesson 01 first

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 37.01 | [Before You Start: Accounts, Budgets and the Teardown Habit](chapters/chapter-37-real-cloud-labs/01-before-you-start-accounts-budgets-teardown.md) | ⬜ todo |  |  |
| 37.02 | [AWS: S3, Glue, Athena and Step Functions](chapters/chapter-37-real-cloud-labs/02-aws-s3-glue-athena-step-functions.md) | ⬜ todo |  |  |
| 37.03 | [Azure: ADLS Gen2, Data Factory and a Fabric Warehouse](chapters/chapter-37-real-cloud-labs/03-azure-adls-adf-fabric.md) | ⬜ todo |  |  |
| 37.04 | [Google Cloud: GCS, BigQuery and Workflows](chapters/chapter-37-real-cloud-labs/04-gcp-gcs-bigquery-workflows.md) | ⬜ todo |  |  |
| 37.05 | [Databricks Free Edition: Unity Catalog, Auto Loader and Lakeflow](chapters/chapter-37-real-cloud-labs/05-databricks-free-edition-lakeflow.md) | ⬜ todo |  |  |
| 37.06 | [Snowflake Trial: Resource Monitors, COPY INTO and Dynamic Tables](chapters/chapter-37-real-cloud-labs/06-snowflake-trial-dynamic-tables.md) | ⬜ todo |  |  |
| 37.07 | [Cost: Estimating Before You Build and Reading the Bill After](chapters/chapter-37-real-cloud-labs/07-cost-estimation-and-reading-the-bill.md) | ⬜ todo |  |  |
| 37.08 | [Proving It: Portfolio Evidence and Interview Stories](chapters/chapter-37-real-cloud-labs/08-proving-it-portfolio-and-interview-stories.md) | ⬜ todo |  |  |
| 37.09 | [Mini Project: One Pipeline, Five Platforms](chapters/chapter-37-real-cloud-labs/09-mini-project-one-pipeline-five-platforms.md) | ⬜ todo |  |  |
| 37.10 | [Exercises](chapters/chapter-37-real-cloud-labs/10-exercises.md) | ⬜ todo |  |  |
| 37.11 | [Solutions](chapters/chapter-37-real-cloud-labs/11-solutions.md) | ⬜ todo |  |  |
| 37.12 | [Interview Questions](chapters/chapter-37-real-cloud-labs/12-interview-questions.md) | ⬜ todo |  |  |
| 37.13 | [Practice Plan and Checklist](chapters/chapter-37-real-cloud-labs/13-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 37.RUN | Run the labs, mini project and tests: [project/run_local.sh](chapters/chapter-37-real-cloud-labs/project/run_local.sh) · tests in [project/tests/](chapters/chapter-37-real-cloud-labs/project/tests/) | ⬜ todo |  |  |
| 37.BUD | Before any real-cloud row: accounts with MFA, budget alerts and the teardown habit set up ([lesson 01](chapters/chapter-37-real-cloud-labs/01-before-you-start-accounts-budgets-teardown.md)) | ⬜ todo |  |  |
| 37.AWS | Real cloud (optional): AWS (S3, Glue, Athena, Step Functions), see [lesson 02](chapters/chapter-37-real-cloud-labs/02-aws-s3-glue-athena-step-functions.md). Deploy, compare with the local result, tear down, note the cost | ⬜ todo |  |  |
| 37.AZ | Real cloud (optional): Azure and Fabric (ADLS, ADF, Fabric trial), see [lesson 03](chapters/chapter-37-real-cloud-labs/03-azure-adls-adf-fabric.md). Deploy, compare with the local result, tear down, note the cost | ⬜ todo |  |  |
| 37.GCP | Real cloud (optional): GCP (GCS, BigQuery, Workflows), see [lesson 04](chapters/chapter-37-real-cloud-labs/04-gcp-gcs-bigquery-workflows.md). Deploy, compare with the local result, tear down, note the cost | ⬜ todo |  |  |
| 37.DBX | Real cloud (optional): Databricks Free Edition (Lakeflow), see [lesson 05](chapters/chapter-37-real-cloud-labs/05-databricks-free-edition-lakeflow.md). Deploy, compare with the local result, tear down, note the cost | ⬜ todo |  |  |
| 37.SF | Real cloud (optional): Snowflake trial (dynamic tables), see [lesson 06](chapters/chapter-37-real-cloud-labs/06-snowflake-trial-dynamic-tables.md). Deploy, compare with the local result, tear down, note the cost | ⬜ todo |  |  |

## Ch 38: Extra Skills

> Open: [chapters/chapter-38-extra-skills/](chapters/chapter-38-extra-skills/README.md) · **Start when:** any time after Ch 12 · Labs need: Python 3.13 (the version the labs were tested with) and Java for PySpark. The Scala step needs JDK 17 or 21 and coursier; `run_local.sh` skips it if they are missing. `BIG=1` needs about 8 GB of RAM

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 38.01 | [Spark in Scala and Java (a reading-first primer)](chapters/chapter-38-extra-skills/01-spark-scala-and-java-primer.md) | ⬜ todo |  |  |
| 38.02 | [Single-node engines: Polars, DuckDB and Arrow](chapters/chapter-38-extra-skills/02-single-node-engines-polars-duckdb-arrow.md) | ⬜ todo |  |  |
| 38.03 | [Choosing the engine (and when not to use Spark)](chapters/chapter-38-extra-skills/03-choosing-the-engine.md) | ⬜ todo |  |  |
| 38.04 | [Regulated domains: payments, health, finance, banking and privacy law](chapters/chapter-38-extra-skills/04-regulated-domains-pci-hipaa-sox-banking.md) | ⬜ todo |  |  |
| 38.05 | [Other orchestrators and transform tools: Dagster, Prefect, Kestra, SQLMesh, dbt Fusion](chapters/chapter-38-extra-skills/05-other-orchestrators-and-transform-tools.md) | ⬜ todo |  |  |
| 38.06 | [Enterprise ingestion: Excel, legacy files, SFTP, SAP and Salesforce](chapters/chapter-38-extra-skills/06-enterprise-ingestion-excel-legacy-sftp.md) | ⬜ todo |  |  |
| 38.07 | [Mini project: FoodRun partner intake](chapters/chapter-38-extra-skills/07-mini-project-partner-intake.md) | ⬜ todo |  |  |
| 38.08 | [Exercises](chapters/chapter-38-extra-skills/08-exercises.md) | ⬜ todo |  |  |
| 38.09 | [Solutions](chapters/chapter-38-extra-skills/09-solutions.md) | ⬜ todo |  |  |
| 38.10 | [Interview Questions](chapters/chapter-38-extra-skills/10-interview-questions.md) | ⬜ todo |  |  |
| 38.11 | [Practice Plan and Checklist](chapters/chapter-38-extra-skills/11-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 38.RUN | Run the labs, mini project and tests: [project/run_local.sh](chapters/chapter-38-extra-skills/project/run_local.sh) · tests in [project/tests/](chapters/chapter-38-extra-skills/project/tests/) | ⬜ todo |  |  |
