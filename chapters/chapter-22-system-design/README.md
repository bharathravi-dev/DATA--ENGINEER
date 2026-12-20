# Chapter 22: Data Engineering System Design ⭐

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-22-data-engineering-system-design-) (Part F: Interview Preparation).
> Previous: [Chapter 21: AI for Data Engineers](../chapter-21-ai-for-data-engineers/README.md) · Next: [Chapter 23: Production Scenario Questions](../chapter-23-production-scenarios/README.md)
>
> **Before you start:** Finish Ch 20 and Ch 21 (and Ch 4 for modeling). Needs Python and DuckDB; no Docker, cloud account or cluster.

## Why this chapter matters
- **Every mid-level and senior data engineering loop has a design round.** It's where you show you can put Ch 1–21 together.
- **There's no single right answer**, but there is a right way to work: clarify, estimate, design, go deep, name trade-offs. That way can be practised.
- **The hard parts are the same everywhere:** late data, idempotent reruns, ordering, history, small files, reconciliation. This chapter makes you prove each one in code.

## How this chapter is organised
A framework and an estimation lesson, then the roadmap's six designs, each with a lab that runs the hardest part locally (DuckDB, Parquet and plain Python, scaled down): idempotent reruns with late data at 3M events, event-time windows and watermarks, CDC ordering with tombstones, an SCD2 star schema with reconciliation, stateful fraud features, and three-level migration reconciliation. A design reviewer script checks your written designs for the points interviewers always probe. Labs ran on 2026-12-15; outputs in [project/results/](project/results/).

| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-system-design-framework.md](01-system-design-framework.md) ⭐⭐ | Five phases, the 8 points, clarifying questions, trade-off language | | 45 min |
| [02-capacity-estimation.md](02-capacity-estimation.md) ⭐⭐ | Numbers to memorise; events → MB/s → TB → files, partitions, cores, transfer time | lab 01 | 45 min |
| [03-batch-pipeline-1-billion-events.md](03-batch-pipeline-1-billion-events.md) ⭐⭐ | Event vs ingest date, idempotent partition overwrite, dedup, late data, small files | lab 02 | 1 hr |
| [04-realtime-clickstream-analytics.md](04-realtime-clickstream-analytics.md) ⭐⭐ | Event time, watermarks, state, exactly-once sinks, stream + batch correction, serving | lab 03 | 1 hr |
| [05-cdc-into-lakehouse.md](05-cdc-into-lakehouse.md) ⭐⭐ | Log-based CDC, LSN ordering, tombstones, snapshot + stream, SCD2 history | lab 04 | 1 hr |
| [06-ecommerce-data-warehouse.md](06-ecommerce-data-warehouse.md) ⭐ | Grain, star schema, SCD2 vs type 1, reconciliation, semantic layer | lab 05 | 1 hr |
| [07-realtime-fraud-detection.md](07-realtime-fraud-detection.md) ⭐ | Online vs offline paths, stateful features, latency budgets, rules vs models, labels | lab 06 | 1 hr |
| [08-hadoop-to-cloud-migration.md](08-hadoop-to-cloud-migration.md) ⭐ | Strategy, waves, data transfer, semantic translation, three-level reconciliation, cutover | lab 07 | 1 hr |
| [09-mini-project-foodrun-platform-design.md](09-mini-project-foodrun-platform-design.md) ⭐⭐ | **Mini project:** a full 45-minute mock design, checked by `design_review.py`, with follow-ups | project | 2 hrs |
| [10-exercises.md](10-exercises.md) | 22 exercises | | |
| [11-solutions.md](11-solutions.md) | Solutions (5 checked by a script) | | |
| [12-interview-questions.md](12-interview-questions.md) | 10 design prompts, 15 in-round questions, rapid-fire | | |
| [13-practice-plan-and-checklist.md](13-practice-plan-and-checklist.md) | 7-day plan and roadmap checklist | | |

### Part 2: more designs (added after the gap report)
Seven more designs with labs, plus pivot drills: [more-designs/README.md](more-designs/README.md).

| File | Design | Lab |
|---|---|---|
| [more-designs/01-ad-click-attribution.md](more-designs/01-ad-click-attribution.md) | Ad-click attribution with dedup and bot filtering | more_01 |
| [more-designs/02-iot-time-series-platform.md](more-designs/02-iot-time-series-platform.md) | IoT / time-series platform | more_02 |
| [more-designs/03-multi-tenant-saas-analytics.md](more-designs/03-multi-tenant-saas-analytics.md) | Multi-tenant SaaS analytics | more_03 |
| [more-designs/04-ml-feature-platform.md](more-designs/04-ml-feature-platform.md) | ML feature platform, point-in-time joins | more_04 |
| [more-designs/05-logging-observability-platform.md](more-designs/05-logging-observability-platform.md) | Logging and observability platform | more_05 |
| [more-designs/06-gdpr-deletion-at-scale.md](more-designs/06-gdpr-deletion-at-scale.md) | GDPR / DPDP deletion at scale | more_06 |
| [more-designs/07-multi-region-data-platform.md](more-designs/07-multi-region-data-platform.md) | Multi-region, residency and DR | more_07 |
| [more-designs/08-pivots-during-a-design-round.md](more-designs/08-pivots-during-a-design-round.md) | Handling pivots mid-round | drills |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
2. `./run_labs.sh` runs the 7 labs (about 30 seconds; lab 02 writes ~3M events to `work/`).
3. `./run_local.sh` runs the 9 tests, the design review of the sample design, and the checked solutions.
4. Part 2: `pip install -r requirements-more.txt && ./run_more_labs.sh` runs the 7 more-design labs (about 30 seconds).
No Docker, cloud account or cluster needed.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 4: grain, star schemas, SCD2 | Ch 23: production scenarios are the "deep dive" part of a design round |
| Ch 7, 11: Delta, partitioning, small files, skew | Ch 25: lambda/kappa/lakehouse, mesh, ADRs for design decisions |
| Ch 13–14: Kafka, Structured Streaming, CDC | Ch 26: NFRs in depth (capacity, reliability, security, cost) |
| Ch 17–18: warehouses, cloud services | Ch 27: platform engineering and migrations at company scale |
| Ch 20: quality, monitoring, SLOs; Ch 21: online features, RAG | Ch 28: design docs, C4 diagrams, explaining trade-offs |

## Key references
| Resource | Why |
|---|---|
| *Designing Data-Intensive Applications*, Martin Kleppmann | The foundation for every design round |
| *Streaming Systems*, Akidau, Chernyak, Lax | Event time, watermarks, exactly-once |
| [Debezium documentation](https://debezium.io/documentation/) | CDC connectors, snapshots, envelope format |
| [Databricks AUTO CDC / APPLY CHANGES](https://docs.databricks.com/aws/en/dlt/cdc) ⚠️ VERIFY URL | Managed CDC apply with SCD1/SCD2 |
| [AWS](https://aws.amazon.com/architecture/), [Azure](https://learn.microsoft.com/en-us/azure/architecture/), [Google Cloud](https://cloud.google.com/architecture) architecture centres | Reference architectures to critique |
| [Uber](https://www.uber.com/blog/engineering/), [Netflix](https://netflixtechblog.com/), [Airbnb](https://medium.com/airbnb-engineering) engineering blogs | Real designs at scale |
