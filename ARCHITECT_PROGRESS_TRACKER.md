# 🟠 Architect Level Progress Tracker (Ch 25–28)

This is your daily checklist for the 🟠 Architect level of the [roadmap](DATA_ENGINEERING_ROADMAP.md#the-level-ladder-beginner--architect).
It has one row for each lesson, lab run and test run in Chapters 25–28, plus the steps of the architect practice ladder.
Mark what you finished, save, and push. Git then keeps a dated record of every day you studied.

It follows [ADVANCED_PROGRESS_TRACKER.md](ADVANCED_PROGRESS_TRACKER.md) (Ch 13–24).
The gap-fill chapters (Ch 29–38) have their own tracker: [GAP_FILL_PROGRESS_TRACKER.md](GAP_FILL_PROGRESS_TRACKER.md).
The roadmap's advice for this level: read it lightly now so the words feel familiar, and study it properly
once you have shipped pipelines at work ([Part G](DATA_ENGINEERING_ROADMAP.md#part-g-path-to-data-engineering-architect)).

## How to use it every day

1. **Mark your work.** Find the row for each thing you worked on today. In its **Status** cell, type
   `done` if you finished it, or `doing` if you started it. You do not need to type the emoji or the date.
2. **Save the file.**
3. **Run one command** from the repo root:

   ```bash
   python3 tools/progress.py --level architect --log "Ch 25 lessons 1-2" --hours 1 --push
   ```

   This command:
   - turns `done` and `doing` into ✅ and 🟡;
   - fills today's date on every row you just marked done;
   - updates the summary and streak below;
   - adds today's line to the Daily log;
   - commits only this file as `progress (architect): YYYY-MM-DD (...)` and pushes it to GitHub.

   Leave out `--push` to check the result before you commit. Use `--date 2026-12-16` to log a day you missed.

**Without the script:** type `✅ done` and the date (`YYYY-MM-DD`) yourself, add a Daily log row, then run
`git add ARCHITECT_PROGRESS_TRACKER.md && git commit -m "progress (architect): YYYY-MM-DD" && git push`.

**To see your history:** run `git log --oneline -- ARCHITECT_PROGRESS_TRACKER.md`.
There is one commit for each day you studied.

**Status values:** ⬜ todo · 🟡 doing · ✅ done

**Row IDs:** `26.05` is Ch 26 lesson 5. `LAB` and `RUN` rows run the chapter's project scripts, and `TEST` rows run its tests.
`PL` rows in Ch 28 are the steps of the architect practice ladder.

## Progress summary

<!-- summary:start -->
| Chapter | Done | Doing | Total | Progress |
|---|---|---|---|---|
| [Ch 25: Architecture Patterns & Trade-offs](#ch-25-architecture-patterns--trade-offs) | 0 | 0 | 19 | ░░░░░░░░░░ 0% |
| [Ch 26: Non-functional Requirements](#ch-26-non-functional-requirements) | 0 | 0 | 20 | ░░░░░░░░░░ 0% |
| [Ch 27: Platform Engineering & Operating Model](#ch-27-platform-engineering--operating-model) | 0 | 0 | 17 | ░░░░░░░░░░ 0% |
| [Ch 28: Architect Skills Beyond Technology](#ch-28-architect-skills-beyond-technology) | 0 | 0 | 21 | ░░░░░░░░░░ 0% |
| **All Architect** | **0** | **0** | **77** | **░░░░░░░░░░ 0%** |

Last updated: **2026-12-17** · Days logged: **0** · Current streak: **0 day(s)** · Finished today: **0**
<!-- summary:end -->

## Level proof

The roadmap says you have reached 🟠 Architect when you have written design docs and ADRs,
and other people have reviewed your designs. Tick each box (`[x]`) when it is true.

- [ ] **ADRs written for your own projects** (one for every key decision; see the [Ch 25 example ADRs](chapters/chapter-25-architecture-patterns/project/adrs/README.md)). Link: _add it here_
- [ ] **A design doc written** (start from the [Ch 28 FoodRun design doc mini-project](chapters/chapter-28-architect-skills/10-mini-project-foodrun-design-doc.md)). Link: _add it here_
- [ ] **A design reviewed by someone else** (a colleague, a mentor or a community review; see [Ch 28: reviewing designs](chapters/chapter-28-architect-skills/06-reviewing-designs-and-code.md)). Who and when: _add it here_
- [ ] Optional, later: **a cloud architect certification** ([roadmap: practice ladder](DATA_ENGINEERING_ROADMAP.md#architect-practice-ladder); check the current name and exam code before booking). Date: _add it here_

Also worth doing: each chapter's exercises **without looking at the solutions**.

- [ ] [Ch 25 Architecture patterns exercises](chapters/chapter-25-architecture-patterns/13-exercises.md)
- [ ] [Ch 26 Non-functional requirements exercises](chapters/chapter-26-non-functional-requirements/14-exercises.md)
- [ ] [Ch 27 Platform engineering exercises](chapters/chapter-27-platform-engineering/11-exercises.md)
- [ ] [Ch 28 Architect skills exercises](chapters/chapter-28-architect-skills/11-exercises.md)

## Daily log

The newest day is at the top. `tools/progress.py --log` fills this in for you.

<!-- log:start -->
| Date | Hours | What I did | Items finished |
|---|---|---|---|
<!-- log:end -->

---

# Chapter checklists

## Ch 25: Architecture Patterns & Trade-offs

> Open: [chapters/chapter-25-architecture-patterns/](chapters/chapter-25-architecture-patterns/README.md) · Labs need: Python 3.13 (the version the labs were tested with) and `pip install -r requirements.txt`; no Java, Spark or cloud account (DuckDB, pandas, pyarrow, deltalake, pyiceberg, PyYAML, pytest)

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 25.01 | [01 · Lambda vs Kappa vs Lakehouse ⭐⭐](chapters/chapter-25-architecture-patterns/01-lambda-kappa-lakehouse.md) | ⬜ todo |  |  |
| 25.02 | [02 · Medallion at Company Scale ⭐⭐](chapters/chapter-25-architecture-patterns/02-medallion-at-company-scale.md) | ⬜ todo |  |  |
| 25.03 | [03 · Data Mesh, Data Fabric and Team Models ⭐⭐](chapters/chapter-25-architecture-patterns/03-data-mesh-fabric-team-models.md) | ⬜ todo |  |  |
| 25.04 | [04 · Event-Driven Architecture, Event Sourcing and CQRS ⭐](chapters/chapter-25-architecture-patterns/04-event-driven-event-sourcing-cqrs.md) | ⬜ todo |  |  |
| 25.05 | [05 · Warehouse vs Lakehouse; Delta vs Iceberg vs Hudi ⭐⭐](chapters/chapter-25-architecture-patterns/05-warehouse-lakehouse-table-formats.md) | ⬜ todo |  |  |
| 25.06 | [06 · Batch vs Streaming, and Real-time Analytics Stores ⭐⭐](chapters/chapter-25-architecture-patterns/06-batch-streaming-realtime-olap.md) | ⬜ todo |  |  |
| 25.07 | [07 · Build vs Buy, Managed vs Self-hosted, Polyglot Persistence ⭐⭐](chapters/chapter-25-architecture-patterns/07-build-vs-buy-polyglot-persistence.md) | ⬜ todo |  |  |
| 25.08 | [08 · Architecture Decision Records (ADRs) ⭐⭐](chapters/chapter-25-architecture-patterns/08-architecture-decision-records.md) | ⬜ todo |  |  |
| 25.09 | [09 · Semantic Layer / Metrics Layer ⭐⭐](chapters/chapter-25-architecture-patterns/09-semantic-layer.md) | ⬜ todo |  |  |
| 25.10 | [10 · Data Contracts ⭐⭐](chapters/chapter-25-architecture-patterns/10-data-contracts.md) | ⬜ todo |  |  |
| 25.11 | [11 · Sharing Data, Reverse ETL, APIs and Feature Serving ⭐](chapters/chapter-25-architecture-patterns/11-sharing-reverse-etl-feature-serving.md) | ⬜ todo |  |  |
| 25.12 | [12 · Mini Project: FoodRun Architecture Decision Pack ⭐⭐](chapters/chapter-25-architecture-patterns/12-mini-project-foodrun-decision-pack.md) | ⬜ todo |  |  |
| 25.13 | [13 · Exercises](chapters/chapter-25-architecture-patterns/13-exercises.md) | ⬜ todo |  |  |
| 25.14 | [14 · Solutions](chapters/chapter-25-architecture-patterns/14-solutions.md) | ⬜ todo |  |  |
| 25.15 | [15 · Interview Questions: Architecture Patterns & Trade-offs](chapters/chapter-25-architecture-patterns/15-interview-questions.md) | ⬜ todo |  |  |
| 25.16 | [16 · Practice Plan and Checklist](chapters/chapter-25-architecture-patterns/16-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 25.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-25-architecture-patterns/project/run_labs.sh) | ⬜ todo |  |  |
| 25.RUN | Run the mini-project: [project/run_local.sh](chapters/chapter-25-architecture-patterns/project/run_local.sh) | ⬜ todo |  |  |
| 25.TEST | Project tests pass: `python -m pytest -q tests` in [project/tests/](chapters/chapter-25-architecture-patterns/project/tests/test_architecture.py) | ⬜ todo |  |  |

## Ch 26: Non-functional Requirements

> Open: [chapters/chapter-26-non-functional-requirements/](chapters/chapter-26-non-functional-requirements/README.md) · Labs need: Python 3.13 (the version the labs were tested with) and `pip install -r requirements.txt`; no Java, Spark or cloud account (DuckDB, pandas, pyarrow, deltalake, cryptography, PyYAML, pytest)

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 26.01 | [01 · Capacity Estimation ⭐⭐](chapters/chapter-26-non-functional-requirements/01-capacity-estimation.md) | ⬜ todo |  |  |
| 26.02 | [02 · Throughput, Latency and Freshness Targets ⭐⭐](chapters/chapter-26-non-functional-requirements/02-throughput-latency-freshness.md) | ⬜ todo |  |  |
| 26.03 | [03 · Data Layout That Survives 10× Growth ⭐⭐](chapters/chapter-26-non-functional-requirements/03-data-layout-for-10x-growth.md) | ⬜ todo |  |  |
| 26.04 | [04 · SLA vs SLO vs SLI, and Error Budgets ⭐⭐](chapters/chapter-26-non-functional-requirements/04-sla-slo-sli-error-budgets.md) | ⬜ todo |  |  |
| 26.05 | [05 · Idempotency, End-to-End Exactly-Once, Replay and Backfill ⭐⭐](chapters/chapter-26-non-functional-requirements/05-idempotency-exactly-once-replay-backfill.md) | ⬜ todo |  |  |
| 26.06 | [06 · Disaster Recovery: RPO and RTO ⭐⭐](chapters/chapter-26-non-functional-requirements/06-disaster-recovery-rpo-rto.md) | ⬜ todo |  |  |
| 26.07 | [07 · Failure Handling: Retries, Poison Messages and Dead-Letter Queues ⭐](chapters/chapter-26-non-functional-requirements/07-failure-handling-dlq-retries.md) | ⬜ todo |  |  |
| 26.08 | [08 · Identity, Least Privilege and Audit ⭐⭐](chapters/chapter-26-non-functional-requirements/08-identity-and-least-privilege.md) | ⬜ todo |  |  |
| 26.09 | [09 · Network, Encryption and Secrets ⭐⭐](chapters/chapter-26-non-functional-requirements/09-network-encryption-secrets.md) | ⬜ todo |  |  |
| 26.10 | [10 · Data Classification Driving Access Rules ⭐](chapters/chapter-26-non-functional-requirements/10-data-classification.md) | ⬜ todo |  |  |
| 26.11 | [11 · Cost Architecture 1: Unit Economics, Tagging, Showback and Chargeback ⭐⭐](chapters/chapter-26-non-functional-requirements/11-unit-economics-showback.md) | ⬜ todo |  |  |
| 26.12 | [12 · Cost Architecture 2: The Levers and the Guardrails ⭐⭐](chapters/chapter-26-non-functional-requirements/12-cost-levers-and-guardrails.md) | ⬜ todo |  |  |
| 26.13 | [13 · Mini Project: FoodRun NFR Scorecard ⭐⭐](chapters/chapter-26-non-functional-requirements/13-mini-project-foodrun-nfr-scorecard.md) | ⬜ todo |  |  |
| 26.14 | [14 · Exercises](chapters/chapter-26-non-functional-requirements/14-exercises.md) | ⬜ todo |  |  |
| 26.15 | [15 · Solutions](chapters/chapter-26-non-functional-requirements/15-solutions.md) | ⬜ todo |  |  |
| 26.16 | [16 · Interview Questions: Non-functional Requirements](chapters/chapter-26-non-functional-requirements/16-interview-questions.md) | ⬜ todo |  |  |
| 26.17 | [17 · Practice Plan and Checklist](chapters/chapter-26-non-functional-requirements/17-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 26.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-26-non-functional-requirements/project/run_labs.sh) | ⬜ todo |  |  |
| 26.RUN | Run the mini-project: [project/run_local.sh](chapters/chapter-26-non-functional-requirements/project/run_local.sh) | ⬜ todo |  |  |
| 26.TEST | Project tests pass: `python -m pytest -q tests` in [project/tests/](chapters/chapter-26-non-functional-requirements/project/tests/test_nfr.py) | ⬜ todo |  |  |

## Ch 27: Platform Engineering & Operating Model

> Open: [chapters/chapter-27-platform-engineering/](chapters/chapter-27-platform-engineering/README.md) · Labs need: Python 3.13 (the version the labs were tested with) and `pip install -r requirements.txt`; no Java, Spark or cloud account (DuckDB, pandas, numpy, pyarrow, deltalake, PyYAML, pytest); Terraform and OPA are optional, lab 03 falls back to Python without them

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 27.01 | [01 · Internal Data Platforms, Golden Paths and Self-serve Ingestion ⭐⭐](chapters/chapter-27-platform-engineering/01-golden-paths-self-serve.md) | ⬜ todo |  |  |
| 27.02 | [02 · Environment Layout: dev / test / prod, Workspaces and Cloud Accounts ⭐⭐](chapters/chapter-27-platform-engineering/02-environments-workspaces-accounts.md) | ⬜ todo |  |  |
| 27.03 | [03 · Infrastructure as Code at Scale: Modules and Policy as Code ⭐⭐⭐](chapters/chapter-27-platform-engineering/03-iac-at-scale-policy-as-code.md) | ⬜ todo |  |  |
| 27.04 | [04 · The Testing Pyramid for Pipelines, in CI/CD ⭐⭐](chapters/chapter-27-platform-engineering/04-testing-pyramid-for-pipelines.md) | ⬜ todo |  |  |
| 27.05 | [05 · Metadata, Catalog and Lineage Strategy ⭐⭐](chapters/chapter-27-platform-engineering/05-catalog-lineage-strategy.md) | ⬜ todo |  |  |
| 27.06 | [06 · Multi-cloud and Hybrid: When It's Worth It ⭐⭐](chapters/chapter-27-platform-engineering/06-multi-cloud-hybrid.md) | ⬜ todo |  |  |
| 27.07 | [07 · Migrations: Strangler Pattern, Parallel Runs and Reconciliation ⭐⭐⭐](chapters/chapter-27-platform-engineering/07-migrations-strangler-parallel-run.md) | ⬜ todo |  |  |
| 27.08 | [08 · Governance Operating Model: Owners, Stewards, Review Boards ⭐⭐](chapters/chapter-27-platform-engineering/08-governance-operating-model.md) | ⬜ todo |  |  |
| 27.09 | [09 · The AI Data Platform: RAG at Scale, Index Refresh, Evaluation, Guardrails, Cost ⭐⭐⭐](chapters/chapter-27-platform-engineering/09-ai-data-platform.md) | ⬜ todo |  |  |
| 27.10 | [10 · Mini Project: The FoodRun Data Platform Blueprint ⭐⭐⭐](chapters/chapter-27-platform-engineering/10-mini-project-foodrun-platform-blueprint.md) | ⬜ todo |  |  |
| 27.11 | [11 · Exercises](chapters/chapter-27-platform-engineering/11-exercises.md) | ⬜ todo |  |  |
| 27.12 | [12 · Solutions](chapters/chapter-27-platform-engineering/12-solutions.md) | ⬜ todo |  |  |
| 27.13 | [13 · Interview Questions: Platform Engineering and Operating Model](chapters/chapter-27-platform-engineering/13-interview-questions.md) | ⬜ todo |  |  |
| 27.14 | [14 · Practice Plan and Checklist](chapters/chapter-27-platform-engineering/14-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 27.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-27-platform-engineering/project/run_labs.sh) | ⬜ todo |  |  |
| 27.RUN | Run the mini-project: [project/run_local.sh](chapters/chapter-27-platform-engineering/project/run_local.sh) | ⬜ todo |  |  |
| 27.TEST | Project tests pass: `python -m pytest -q tests` in [project/tests/](chapters/chapter-27-platform-engineering/project/tests/test_platform.py) | ⬜ todo |  |  |

## Ch 28: Architect Skills Beyond Technology

> Open: [chapters/chapter-28-architect-skills/](chapters/chapter-28-architect-skills/README.md) · Labs need: Python 3.13 (the version the labs were tested with) and `pip install -r requirements.txt`; no Java, Spark or cloud account (only PyYAML and pytest: this chapter is about thinking)

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 28.01 | [01 · Turning a Business Problem into Requirements ⭐⭐](chapters/chapter-28-architect-skills/01-requirements-from-business-problems.md) | ⬜ todo |  |  |
| 28.02 | [02 · Clear Diagrams: the C4 Model and Data-flow Diagrams ⭐⭐](chapters/chapter-28-architect-skills/02-c4-and-data-flow-diagrams.md) | ⬜ todo |  |  |
| 28.03 | [03 · Writing Design Docs ⭐⭐](chapters/chapter-28-architect-skills/03-writing-design-docs.md) | ⬜ todo |  |  |
| 28.04 | [04 · Explaining Trade-offs to Non-technical People ⭐⭐](chapters/chapter-28-architect-skills/04-explaining-tradeoffs-to-non-technical-people.md) | ⬜ todo |  |  |
| 28.05 | [05 · Estimating Effort and Planning a Phased Delivery Roadmap ⭐⭐](chapters/chapter-28-architect-skills/05-estimation-and-phased-roadmaps.md) | ⬜ todo |  |  |
| 28.06 | [06 · Reviewing Other Engineers' Designs and Code ⭐⭐](chapters/chapter-28-architect-skills/06-reviewing-designs-and-code.md) | ⬜ todo |  |  |
| 28.07 | [07 · Mentoring Juniors ⭐](chapters/chapter-28-architect-skills/07-mentoring-juniors.md) | ⬜ todo |  |  |
| 28.08 | [08 · Working with Stakeholders, Including Saying "No" with Reasons ⭐⭐](chapters/chapter-28-architect-skills/08-stakeholders-and-saying-no.md) | ⬜ todo |  |  |
| 28.09 | [09 · The Architect Practice Ladder ⭐⭐](chapters/chapter-28-architect-skills/09-architect-practice-ladder.md) | ⬜ todo |  |  |
| 28.10 | [10 · Mini Project: FoodRun's Data Platform Design Doc, 1,000 to 10 Million Orders a Day ⭐⭐⭐](chapters/chapter-28-architect-skills/10-mini-project-foodrun-design-doc.md) | ⬜ todo |  |  |
| 28.11 | [11 · Exercises](chapters/chapter-28-architect-skills/11-exercises.md) | ⬜ todo |  |  |
| 28.12 | [12 · Solutions](chapters/chapter-28-architect-skills/12-solutions.md) | ⬜ todo |  |  |
| 28.13 | [13 · Interview Questions: Architect Skills Beyond Technology](chapters/chapter-28-architect-skills/13-interview-questions.md) | ⬜ todo |  |  |
| 28.14 | [14 · Practice Plan, Checklist and What Comes Next](chapters/chapter-28-architect-skills/14-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 28.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-28-architect-skills/project/run_labs.sh) | ⬜ todo |  |  |
| 28.RUN | Run the mini-project: [project/run_local.sh](chapters/chapter-28-architect-skills/project/run_local.sh) | ⬜ todo |  |  |
| 28.TEST | Project tests pass: `python -m pytest -q tests` in [project/tests/](chapters/chapter-28-architect-skills/project/tests/test_tools.py) | ⬜ todo |  |  |
| 28.PL1 | Practice ladder ([roadmap](DATA_ENGINEERING_ROADMAP.md#architect-practice-ladder)): re-draw each portfolio project and write one ADR for every key decision | ⬜ todo |  |  |
| 28.PL2 | Practice ladder ([roadmap](DATA_ENGINEERING_ROADMAP.md#architect-practice-ladder)): one-page design doc for FoodRun's data platform, 1,000 to 10 million orders a day, with a cost estimate | ⬜ todo |  |  |
| 28.PL3 | Practice ladder ([roadmap](DATA_ENGINEERING_ROADMAP.md#architect-practice-ladder)): critique a public reference architecture (Databricks, AWS, Azure or GCP architecture centre) | ⬜ todo |  |  |
| 28.PL4 | Practice ladder ([roadmap](DATA_ENGINEERING_ROADMAP.md#architect-practice-ladder)): (optional, later) a cloud architect certification (check the current name and exam code before booking) | ⬜ todo |  |  |
