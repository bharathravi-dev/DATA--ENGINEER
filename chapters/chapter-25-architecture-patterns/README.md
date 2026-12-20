# Chapter 25: Architecture Patterns & Trade-offs

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-25-architecture-patterns--trade-offs) (Part G: Architect).
> Previous: [Chapter 24: DSA Basics & Behavioral Rounds](../chapter-24-dsa-behavioral/README.md) · Next: [Chapter 26: Non-functional Requirements](../chapter-26-non-functional-requirements/README.md)
>
> **Before you start:** Finish Ch 7, 13, 14, 17, 20 and 21. Needs Python, DuckDB, delta-rs and Iceberg.

## Why this chapter matters
- **Architects are paid for trade-offs, not for knowing tools.** "It depends" is only the start of an answer. The rest is what it depends on, and which way FoodRun falls.
- **Patterns repeat.** Lambda, kappa, lakehouse, mesh, CQRS, semantic layers and data contracts each solve one recurring problem. Once you can name the problem, the pattern comes with it.
- **Decisions outlive the people who made them.** An Architecture Decision Record (ADR) written today explains a choice to the engineer who joins in two years.

## How this chapter is organised
Each lesson pairs a pattern with a lab that runs locally in seconds. The labs show the problem the pattern solves with real numbers: lambda's two code paths drifting by ₹560k, a Delta and an Iceberg table built side by side, a naive feature join that flatters a model. The chapter also ships small tools you can reuse at work:

- `decide.py`: a weighted decision matrix with a robustness check.
- `adr.py`: ADR create, lint, supersede and index.
- `mesh_policy.py`: governance rules for data products.
- `semantic.py`: a tiny metrics layer.
- `contract.py`: data contract checks and a CI gate for contract changes.

The mini project combines them into a decision pack for an architecture review. Outputs from 2026-12-15 are in [project/results/](project/results/).

| File | What you'll learn | Time |
|---|---|---|
| [01-lambda-kappa-lakehouse.md](01-lambda-kappa-lakehouse.md) ⭐⭐ | Three ways to combine batch and streaming, and why one code path wins | 1 hr |
| [02-medallion-at-company-scale.md](02-medallion-at-company-scale.md) ⭐⭐ | Owners, SLAs and reconciliation for each layer | 45 min |
| [03-data-mesh-fabric-team-models.md](03-data-mesh-fabric-team-models.md) ⭐⭐ | Data mesh's four principles, data fabric, and central vs hub-and-spoke vs federated teams | 1 hr |
| [04-event-driven-event-sourcing-cqrs.md](04-event-driven-event-sourcing-cqrs.md) ⭐ | Events as the source of truth; read models; when not to use it | 45 min |
| [05-warehouse-lakehouse-table-formats.md](05-warehouse-lakehouse-table-formats.md) ⭐⭐ | Warehouse vs lakehouse; Delta vs Iceberg vs Hudi; avoiding lock-in | 1 hr |
| [06-batch-streaming-realtime-olap.md](06-batch-streaming-realtime-olap.md) ⭐⭐ | Batch, micro-batch and record-at-a-time (Spark vs Flink); ClickHouse, Druid and Pinot | 1 hr |
| [07-build-vs-buy-polyglot-persistence.md](07-build-vs-buy-polyglot-persistence.md) ⭐⭐ | 3-year TCO, managed vs self-hosted, the right database for each job | 1 hr |
| [08-architecture-decision-records.md](08-architecture-decision-records.md) ⭐⭐ | Context, options, decision, consequences; superseding; scoring with robustness | 45 min |
| [09-semantic-layer.md](09-semantic-layer.md) ⭐⭐ | One definition of "revenue"; ratio metrics; the tools | 45 min |
| [10-data-contracts.md](10-data-contracts.md) ⭐⭐ | Producer and consumer promises, breaking-change rules, CI gates, migration | 45 min |
| [11-sharing-reverse-etl-feature-serving.md](11-sharing-reverse-etl-feature-serving.md) ⭐ | Delta Sharing, reverse ETL, APIs over data, point-in-time features | 1 hr |
| [12-mini-project-foodrun-decision-pack.md](12-mini-project-foodrun-decision-pack.md) ⭐⭐ | **Mini project:** an architecture decision pack for FoodRun | 2 hrs |
| [13-exercises.md](13-exercises.md) | 20 exercises | |
| [14-solutions.md](14-solutions.md) | Solutions (8 checked by code) | |
| [15-interview-questions.md](15-interview-questions.md) | 40 architect-level questions with answers | |
| [16-practice-plan-and-checklist.md](16-practice-plan-and-checklist.md) | 3-week plan and roadmap checklist | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (DuckDB, pandas, delta-rs, pyiceberg, PyYAML, pytest; no Spark, no Docker, no cloud).
2. `./run_labs.sh` runs all 11 labs (about 30 seconds). Each lab writes its output to `results/labs/`.
3. `./run_local.sh` runs 9 tests, the mini project and the checked solutions.
4. Read a lesson, run its lab, then change one number in the lab and predict the result before you rerun it.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 7: Delta, Iceberg, Hudi, medallion | Ch 26: the numbers behind the non-functional requirements (capacity, SLOs, RPO and RTO, cost) |
| Ch 13–14: Kafka, Structured Streaming, CDC | Ch 27: golden paths, catalogs and governance at platform scale |
| Ch 17: dbt and cloud warehouses | Ch 28: design docs, C4 diagrams and stakeholder communication |
| Ch 20: quality, catalogs, SLAs (data contracts first appear in lesson 05) | |
| Ch 22: system design framework | |

## Key references
| Resource | Why |
|---|---|
| *Designing Data-Intensive Applications*, Martin Kleppmann | Logs, event sourcing, stream vs batch: the theory under this chapter |
| [Questioning the Lambda Architecture](https://www.oreilly.com/radar/questioning-the-lambda-architecture/), Jay Kreps | Where "kappa" comes from |
| [Data Mesh Principles](https://martinfowler.com/articles/data-mesh-principles.html), Zhamak Dehghani | The four principles, from the source |
| [CQRS](https://martinfowler.com/bliki/CQRS.html) and [Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html), Martin Fowler | Short, careful definitions |
| [Delta Lake](https://docs.delta.io/), [Apache Iceberg](https://iceberg.apache.org/docs/latest/), [Apache Hudi](https://hudi.apache.org/docs/overview) docs | Table formats |
| [ADR GitHub organisation](https://adr.github.io/) | ADR templates and tools |
| [Open Data Contract Standard](https://bitol-io.github.io/open-data-contract-standard/latest/) | A vendor-neutral contract format (⚠️ VERIFY current version) |
| [Delta Sharing](https://delta.io/sharing/) | Open protocol for sharing tables |
