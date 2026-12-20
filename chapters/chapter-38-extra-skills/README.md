# Chapter 38: Extra Skills

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md). Added after the [course gap report](../../COURSE_GAP_REPORT.md) (the P1/P2 gaps: Scala, single-node engines, regulated domains, other orchestrators, enterprise file ingestion).
> Previous: [Chapter 37: Real-Cloud Labs](../chapter-37-real-cloud-labs/README.md) · Next: none, this is the last chapter. Back to the [roadmap](../../DATA_ENGINEERING_ROADMAP.md).
>
> **Before you start:** Any time after Ch 12. Needs Python 3.13 and Java for PySpark; the Scala step needs JDK 17 or 21 and coursier, and `BIG=1` needs about 8 GB RAM.

## Why this chapter matters
- Job descriptions at banks, payment companies, insurers and large enterprises ask for things the core course touched lightly: reading Scala Spark, knowing when Spark is overkill, handling card and health data, working with orchestrators other than Airflow, and loading the Excel and mainframe files that real partners send.
- None of these needs a full chapter on its own. Together they are the difference between "knows the modern stack" and "can work in a regulated enterprise".

## How this chapter is organised
Lessons 01–03 are about engines: Scala/Java Spark, then Polars/DuckDB/Arrow with a real benchmark, then how to choose. Lesson 04 covers regulated domains with working code for PCI, HIPAA and SOX controls. Lesson 05 runs the same pipeline in Dagster, Prefect and SQLMesh. Lesson 06 is enterprise ingestion. The mini project combines 02, 04 and 06.

| File | What you'll learn | Time |
|---|---|---|
| [01-spark-scala-and-java-primer.md](01-spark-scala-and-java-primer.md) ⭐⭐ | Read and build Scala/Java Spark jobs; typed Datasets; lambda vs column filters; Scala version traps | 1.5 hrs |
| [02-single-node-engines-polars-duckdb-arrow.md](02-single-node-engines-polars-duckdb-arrow.md) ⭐⭐⭐ | Polars lazy API, DuckDB SQL on files, Arrow hand-offs, a fair benchmark at 1M/5M/20M rows | 2 hrs |
| [03-choosing-the-engine.md](03-choosing-the-engine.md) ⭐⭐⭐ | When not to use Spark; a decision table; cost of start-up; mixed-engine patterns | 45 min |
| [04-regulated-domains-pci-hipaa-sox-banking.md](04-regulated-domains-pci-hipaa-sox-banking.md) ⭐⭐⭐ | PCI DSS v4.0.1 tokenization and Luhn scanning, HIPAA Safe Harbor and k-anonymity, SOX ITGCs and hash-chained logs, RBI localisation, DPDP Act and GDPR | 2.5 hrs |
| [05-other-orchestrators-and-transform-tools.md](05-other-orchestrators-and-transform-tools.md) ⭐⭐ | Dagster assets and checks, Prefect flows and retries, Kestra YAML, SQLMesh plans and incrementals, dbt Fusion | 2 hrs |
| [06-enterprise-ingestion-excel-legacy-sftp.md](06-enterprise-ingestion-excel-legacy-sftp.md) ⭐⭐⭐ | Human Excel reports, cp1252 CSV, fixed-width copybook files, production SFTP, SAP and Salesforce patterns | 2 hrs |
| [07-mini-project-partner-intake.md](07-mini-project-partner-intake.md) ⭐⭐⭐ | **Mini project:** SFTP → parse → reconcile → mask → load → audit log | 2 hrs |
| [08-exercises.md](08-exercises.md) | 10 exercises | |
| [09-solutions.md](09-solutions.md) | Solutions (6 checked by code) | |
| [10-interview-questions.md](10-interview-questions.md) | 34 questions + rapid fire | |
| [11-practice-plan-and-checklist.md](11-practice-plan-and-checklist.md) | 2-week plan and checklist | |

## How to use this chapter
All the code for this chapter is in [project/](project/); its [README](project/README.md) explains each folder.

1. `cd project && ./run_local.sh` creates a virtualenv, generates data, runs the engine benchmark (1M and 5M rows; `BIG=1` adds 20M), the Arrow lab, the Scala and Java jobs if a JDK and coursier are installed, the compliance lab, Dagster, Prefect and SQLMesh, the messy-file and SFTP labs, the mini project, the solutions and 17 tests. About 2–3 minutes after the first install.
2. Read the lessons in order; each one quotes the real output of its lab.
3. Do the mini project's "break it on purpose" steps. They teach more than the happy path.

**What ran for this chapter:** pandas 2.3.3, Polars 2.2.0, DuckDB 1.5.6, PyArrow 26 and PySpark 4.0.1 (local mode) on a 4-core, 15 GB Linux container; Scala 2.13.16 and Java 21 compiled against the PySpark 4.0.1 jars; Dagster 1.13.34, Prefect 3.9.8, SQLMesh 0.237.0; asyncssh 2.24.2 (a real SFTP server on localhost); openpyxl 3.1.5. **NOT RUN here:** Kestra, dbt Fusion, the Dagster and Prefect UIs, SAP and Salesforce extraction, and any real payment, health or banking system. Regulatory facts were checked on 2026-12-16; they change, so check the sources below before relying on them.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 8–12: Spark (PySpark) | Ch 29: interview playbook (use these as stories) |
| Ch 16: Airflow; Ch 17: dbt | Ch 31: capstone (add partner intake to it) |
| Ch 20: data quality and governance | |
| Ch 26: security NFRs, envelope encryption; Ch 27: policy as code | |
| Ch 32–34: Snowflake, GCP, Azure/Fabric | |

## Key references
| Resource | Why |
|---|---|
| [Polars user guide](https://docs.pola.rs/) · [DuckDB docs](https://duckdb.org/docs/) · [Apache Arrow](https://arrow.apache.org/) | Lesson 02 |
| [Spark Scala API](https://spark.apache.org/docs/latest/api/scala/) · [sbt](https://www.scala-sbt.org/) | Lesson 01 |
| [PCI DSS v4.0.1 announcement](https://blog.pcisecuritystandards.org/just-published-pci-dss-v4-0-1) · [future-dated requirements](https://blog.pcisecuritystandards.org/now-is-the-time-for-organizations-to-adopt-the-future-dated-requirements-of-pci-dss-v4-x) | Lesson 04 |
| [HHS de-identification guidance (Safe Harbor)](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html) | Lesson 04 |
| [DPDP Rules 2025 (PIB backgrounder)](https://pib.gov.in/PressReleasePage.aspx?PRID=2190655) | Lesson 04 |
| [Dagster docs](https://docs.dagster.io/) · [Prefect docs](https://docs.prefect.io/) · [Kestra docs](https://kestra.io/docs) | Lesson 05 |
| [SQLMesh docs](https://sqlmesh.readthedocs.io/) · [dbt Fusion releases](https://docs.getdbt.com/docs/fusion/fusion-releases) | Lesson 05 |
| [asyncssh](https://asyncssh.readthedocs.io/) · [openpyxl](https://openpyxl.readthedocs.io/) | Lesson 06 |
