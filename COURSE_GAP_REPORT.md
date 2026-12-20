# Course Gap Report: Beginner → Architect, Interview-Ready

> Audit date: 2026-12-15. Scope: README, roadmap, ADDITIONAL_SYLLABUS and all 28 chapters (576 markdown files, about 755k words).
> Method: I read every chapter's lesson list and ran keyword counts over the full text. Then I compared the course with 2026 job postings, interview loops and platform releases (sources at the end).
> This is a report only. Nothing in the course was changed.

> **Status update (2026-12-17).** Since this audit, most of the gaps below have been filled. The rest of the report is kept as it was written.
>
> | Gap # | Filled by |
> |---|---|
> | 1 BI and dashboards | [Ch 30](chapters/chapter-30-bi-reporting-dashboards/) |
> | 2 End-to-end capstone | [Ch 31](chapters/chapter-31-end-to-end-capstone/) |
> | 3 Product SQL, 4 Interview playbook | [Ch 29](chapters/chapter-29-interview-playbook/) |
> | 5 Real-cloud hands-on | [Ch 37](chapters/chapter-37-real-cloud-labs/) |
> | 6 Snowflake | [Ch 32](chapters/chapter-32-snowflake/) |
> | 7 GCP | [Ch 33](chapters/chapter-33-gcp-deep-dive/) |
> | 8 Azure and Fabric | [Ch 34](chapters/chapter-34-azure-fabric-deep-dive/) |
> | 9 Streaming beyond Spark | [Ch 35](chapters/chapter-35-flink-managed-streaming/) |
> | 10 AI-era data engineering | [Ch 36](chapters/chapter-36-ai-era-data-engineering/) |
> | 11 Production scenarios | [Ch 23 more-scenarios](chapters/chapter-23-production-scenarios/more-scenarios/) (18 more) |
> | 12 System design breadth | [Ch 22 more-designs](chapters/chapter-22-system-design/more-designs/) (8 more) |
> | 13 Ch 1 database handbook | **Yes (2026-12-19).** All 25 guides are drafted in [PROGRESS.md](chapters/chapter-01-sql/database-commands/_maintainer/PROGRESS.md), `validate.sh` passes, and there are 0 broken links. Items marked `⚠️ VERIFY` still need checking against official docs. |
> | 14–18 Nice to have | [Ch 38](chapters/chapter-38-extra-skills/) |
| §4 2026 updates | **Yes (2026-12-20).** [Ch 6 lesson 23: Lakebase](chapters/chapter-06-databricks-platform/23-lakebase-serverless-postgres.md), [Ch 7 lesson 21: Iceberg v3](chapters/chapter-07-lakehouse-delta-lake/21-iceberg-v3-deep-dive.md), [Ch 34 lesson 18: Fabric Runtime 2.0 and materialized lake views](chapters/chapter-34-azure-fabric-deep-dive/18-fabric-runtime-2-and-materialized-lake-views.md). Each has a runnable lab. |

---

## 1. Verdict

The technical core is **strong and deep** from SQL through Spark, Delta, Kafka, streaming, Airflow, dbt, governance, DevOps and architecture. It has runnable labs and about 800 interview questions.

The biggest gaps are in four places:

1. **The serving layer.** There is no BI, reporting or dashboard chapter.
2. **No single end-to-end capstone** that you actually build.
3. **No real-cloud proof.** All cloud work runs on emulators.
4. **The interview process itself:** company loops, take-homes, AI-assisted rounds, product-analytics SQL, and revision sheets.

Snowflake, GCP and Fabric are thin compared with how often job postings ask for them.

---

## 2. What is covered well (keep as is)

| Area | Where | Evidence |
|---|---|---|
| SQL | Ch 1 | 19 lessons, in-browser playground, 84 interview Qs, window functions, MERGE, plans, gaps-and-islands, sessionization |
| Python | Ch 2 | 22 lessons, pandas, APIs, testing, concurrency, 73 Qs |
| Linux, shell, Git | Ch 3 | 21 lessons, 60 Qs |
| Data modeling | Ch 4 | 20 lessons: Kimball, SCD 0–7, Data Vault, OBT, lakehouse modeling, contracts, case studies |
| Hadoop/Hive history | Ch 5 | Enough for legacy and migration questions |
| Databricks | Ch 6 | Unity Catalog, Auto Loader, Lakeflow, Jobs, Bundles, SQL warehouses |
| File and table formats | Ch 7 | Parquet internals, Delta log, liquid clustering, deletion vectors, Iceberg/Hudi, UniForm |
| Spark | Ch 8–11 | Architecture, DataFrames, complex types, tuning (UI, skew, AQE, OOM), Spark 4 |
| Integrations | Ch 12 | REST, JDBC parallel reads, incremental loads |
| Kafka and streaming | Ch 13–14 | Real 3-node KRaft cluster, EOS, schema registry, Connect, watermarks, CDC with Debezium |
| NoSQL | Ch 15 + handbook | Real 3-node Cassandra; MongoDB, Redis, DynamoDB, Cosmos, ES, Neo4j command files |
| Orchestration | Ch 16 | Airflow 3, assets, deferrable sensors, backfills |
| dbt and warehouses | Ch 17 | dbt core, tests, snapshots, macros, CI |
| Data quality and governance | Ch 20 | GX, Soda, PII, GDPR/DPDP erasure, lineage, SLOs |
| DevOps | Ch 19 | Docker, K8s awareness, CI/CD, Terraform modules |
| AI basics | Ch 21 | RAG ingestion, pgvector, chunking evaluation, MLflow, feature stores |
| Interview core | Ch 22–24 | Design framework, 6 designs, 12 incidents, 43 DSA problems, STAR story bank |
| Architect track | Ch 25–28 | Patterns, ADRs, NFRs, DR, FinOps, platform engineering, C4, design docs, stakeholders |
| Certifications | Roadmap | Current (DP-203 marked retired, DP-700 listed) |

---

## 3. Gaps, prioritized

**P0** = missing and costs offers or jobs. **P1** = thin, needs deepening. **P2** = nice to have.

### P0: Missing, high impact

| # | Gap | Evidence today | What to add | Size |
|---|---|---|---|---|
| 1 | **BI, reporting and dashboards** (you asked for this specifically) | No chapter. Power BI appears in 17 files, only in passing. DAX: 7 hits. Power Query: 0. Import vs DirectQuery: 1. Superset, Metabase, Streamlit: 0. Data visualization is in **34%** of DE postings, Power BI in 14%, Tableau in 11%, Looker in 9%. | **New chapter "BI, Reporting & Dashboards":** KPI and metric design; star schema for BI; Power BI (Import, DirectQuery, Direct Lake, DAX basics, RLS, incremental refresh, deployment pipelines); Tableau extract vs live; Looker/LookML; Databricks AI/BI dashboards and Genie; Superset/Metabase/Streamlit hands-on; dashboard performance (aggregates, caching, BI Engine); scheduled report delivery (email, Slack, PDF, Excel); testing dashboard numbers against the source; the semantic layer (UC Metrics, Snowflake semantic views, dbt MetricFlow). **Mini project:** a FoodRun executive dashboard with KPI tests. | 12–14 lessons |
| 2 | **End-to-end capstone** | There are 2 project *guides* and 5 portfolio *ideas*, but nothing built that runs ingest → lake → transform → orchestrate → quality → serve → dashboard → CI/CD → monitoring. | **One capstone you can run locally with Docker Compose:** Postgres CDC + API → Kafka → Spark/Delta Bronze/Silver/Gold → dbt marts → Airflow → GX checks → dashboard → GitHub Actions → alerts. Include an architecture diagram, runbook, cost sheet and a "resume bullets" section. Add an optional cloud variant (see #5). | 1 chapter + code |
| 3 | **Product and analytics SQL** | Funnel: 3 files. Cohort: 4. Retention cohort: 0. Metric-diagnosis questions: none. Product companies (Meta, Amazon, Uber, Flipkart, Swiggy) ask these in most loops. | A lesson plus about 30 problems: DAU/MAU, retention cohorts, funnels, conversion, rolling metrics, attribution, sessions, A/B results. Add "metric dropped 10%, why?" drills. | 2 lessons |
| 4 | **Interview playbook** | Take-home: 0. AI-assisted round: 0. Company loops: a single Amazon LP link. No level expectations (DE I/II, Senior, Staff). No master question bank. No last-week revision sheets. No offer or negotiation guide. Loops have grown from 3–4 rounds to **5–7**, and some now add AI-assisted screens. | **New chapter:** round-by-round loops (screen, SQL, Python/PySpark live coding, modeling, design, behavioral, bar raiser). Company maps: Amazon (LPs), Google, Microsoft, Meta, Walmart/Uber-style product companies, Indian MNCs and service firms (TCS, Infosys, Accenture, Deloitte). Expectations by level. Take-home template and grading. AI-assisted round practice (prompt, validate, correct). A master question index linking all chapters' Qs. One-page cheat sheets per topic. A 30/14/7-day revision plan. Offer comparison and negotiation. | 10–12 lessons |
| 5 | **Real-cloud hands-on** | 249 files carry ⚠️ VERIFY and 142 say NOT RUN. All cloud labs use moto/Azurite emulators. Interviewers ask "what did you deploy on AWS/Azure?" | **A low-cost real-cloud lab track** with budget alerts and teardown scripts. AWS: S3, Glue, Athena, Redshift Serverless, Step Functions. Azure: ADLS, ADF, Databricks, Fabric. GCP: GCS, BigQuery, Dataflow, Composer. Plus Databricks Free Edition and a Snowflake trial. One FoodRun pipeline on each. | 1 lab chapter |

### P1: Thin, deepen

| # | Gap | Evidence today | What to add |
|---|---|---|---|
| 6 | **Snowflake depth** | One 8 KB lesson; handbook page still `todo`. Snowpark: 1 hit. Snowpipe Streaming: 2. Openflow: 0. Cortex AI SQL: 0. No credit or cost model. Snowflake is in 31% of postings. | A mini chapter: architecture, warehouses and credits, resource monitors, Snowpipe and Snowpipe Streaming, streams/tasks, Dynamic Tables, Snowpark, Iceberg tables, Openflow, RBAC/masking, cost queries, SnowPro Core mapping. |
| 7 | **GCP depth** | One 4.9 KB lesson for all of GCP, plus a 6 KB BigQuery lesson. Beam: 2 files. Dataform: 0. GCP is in 25% of postings. | 4–5 lessons: BigQuery (slots/editions, partitioning and clustering, BigQuery ML), Pub/Sub, Dataflow/Beam, Composer, Dataplex, Datastream, Dataform. Map to the Professional Data Engineer cert. |
| 8 | **Azure and Fabric depth** | 3 lessons. Materialized lake views: 0. Eventstream: 2. Real-Time Intelligence/KQL: 1–4. Fabric Data Factory: 3. DP-700 is your recommended cert but the course doesn't fully cover it. | Fabric lakehouse/warehouse, Direct Lake, Data Factory in Fabric, mirroring, Eventstream and KQL, materialized lake views, Runtime 2.0 (Spark 4), capacity and cost, a DP-700 objective map. |
| 9 | **Streaming beyond Spark** | Flink is named in 37 files but has no lesson. Flink SQL and PyFlink: 0. Kinesis, Event Hubs and Pub/Sub get only mentions. | A Flink lesson and lab (when Flink beats Spark, state, event time, Flink SQL), plus a managed-streaming comparison lab. |
| 10 | **AI-era data engineering** | Ch 21 focuses on RAG. MCP: 2 mentions. Text-to-SQL: 1. `ai_query` / AI SQL functions: 1 and 0. No LLM-in-pipeline at scale, AI gateways, or agent-ready data. | Lessons on LLM calls inside pipelines (classify/extract at scale, cost, evaluation), AI SQL functions (Databricks, Snowflake Cortex), text-to-SQL and semantic layers for agents, MCP servers over data, AI gateway governance, and using AI coding assistants safely (also helps with #4). |
| 11 | **Production scenarios** | 12 incidents, 12 interview Qs. | 15–20 more: Kafka consumer lag, stuck Airflow scheduler, warehouse cost spike, source-vs-target reconciliation, DST/timezone bug, PII leak, a backfill colliding with the daily run, API rate limits, permission failures, how to communicate an SLA breach. |
| 12 | **System design breadth** | 6 designs. | Add ad-click attribution with dedup, IoT/time-series, multi-tenant SaaS analytics, an ML feature platform, a logging/observability platform, GDPR deletion at scale, and multi-region. Add practice for "pivots" partway through a round. |
| 13 | **Ch 1 database handbook unfinished** | **Fixed 2026-12-19:** all 25 guides drafted, 0 broken links, `validate.sh` PASS. ~1,800 `⚠️ VERIFY` marks remain for review. | Finish the guides, or remove the dead links and mark them "planned". |

### P2: Nice to have

| # | Gap | Evidence | Add |
|---|---|---|---|
| 14 | Scala/Java for Spark | Scala and Java are each in 12% of postings; not taught | A short "read and write basic Spark Scala" primer |
| 15 | Single-node engines | Polars: 6 files; no "when not to use Spark" lesson | A Polars/DuckDB/Arrow lesson with benchmarks |
| 16 | Regulated domains | HIPAA: 0, SOX: 0, PCI: 7 | One lesson on banking, health and payments compliance patterns |
| 17 | Other orchestrators and transform tools | Dagster/Prefect: 4 files each; SQLMesh: 0; dbt Fusion: 1 | A comparison lesson (awareness) |
| 18 | Excel/SFTP/enterprise ingestion | openpyxl: 1; SAP/Salesforce only mentioned | One lesson on messy enterprise sources and report exports |

---

## 4. 2026 updates the notes don't mention yet

These are worth a line in the relevant chapter, since interviewers like recent features. Status is as announced by the vendors; check before you rely on it.

| Platform | New in 2026 | Course hits | Where |
|---|---|---|---|
| Databricks | Lakebase GA (serverless Postgres), Lakehouse RT, Unity Catalog Metrics, Genie Code, AI Gateway, Catalog Federation | Lakebase 1, UC Metrics 0, Genie Code 1 | Ch 6, 25, 21 |
| Snowflake | Iceberg v3 GA, Openflow GA, Snowflake Datastream (Kafka-compatible), Semantic View Autopilot, CoCo coding agent | All 0–2 | Ch 17 / new Snowflake chapter |
| Microsoft Fabric | Runtime 2.0 (Spark 4, Delta 4), materialized lake views GA, Oracle/SAP mirroring GA, ADF/Synapse migration assistant | 0–8 | Ch 18 |
| Interviews | 5–7 round loops, AI-assisted screens, business-context reasoning, modeling depth expected at senior level | Take-home 0, AI round 0 | New playbook chapter |

---

## 5. Suggested build order

| Step | Work | Why first |
|---|---|---|
| 1 | Interview playbook + product-analytics SQL (#3, #4) | Fastest return for MNC interviews |
| 2 | BI, Reporting & Dashboards chapter (#1) | The biggest missing layer, and you asked for it |
| 3 | End-to-end capstone (#2) | The single best portfolio and interview story |
| 4 | Snowflake, GCP and Fabric deepening (#6–8) + 2026 updates (§4) | Matches posting demand |
| 5 | More scenarios and designs (#11, #12) | Senior-round depth |
| 6 | AI-era lessons + Flink (#9, #10) | Differentiators |
| 7 | Real-cloud lab track (#5) | Needs cloud accounts and a small budget |
| 8 | ~~Handbook finish (#13)~~ (done 2026-12-19) and P2 items | Cleanup |

---

## Sources

- [Data Engineer skills companies want in 2026 (6,877-posting analysis)](https://dev.to/gnana_6392e836fd500a957dc/data-engineer-skills-companies-want-in-2026-6877-posting-analysis-44p9)
- [Data Engineering Interview 2026: What's actually tested now](https://datadriven.io/blog/data-engineering-interview-2026-whats-actually-tested-now)
- [The new data engineer interview (Data Engineer Academy)](https://dataengineeracademy.com/blog/the-new-data-engineer-interview-what-companies-are-testing-in-2026/)
- [Databricks Data + AI Summit 2026 announcements (Atlan)](https://atlan.com/know/ai-agent/databricks/databricks-data-ai-summit-2026-announcements/)
- [Snowflake Summit 2026 announcements (Atlan)](https://atlan.com/know/snowflake/summit-2026-announcements/)
- [FabCon and SQLCon 2026 (Microsoft Azure blog)](https://azure.microsoft.com/blog/fabcon-and-sqlcon-2026-unifying-databases-and-fabric-on-a-single-data-platform/)
- [Best data engineer certifications (DataCamp)](https://www.datacamp.com/blog/best-data-engineer-certifications)
