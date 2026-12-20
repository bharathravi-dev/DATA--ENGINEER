# Chapter 26: Non-functional Requirements

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-26-non-functional-requirements) (Part G: Architect).
> Previous: [Chapter 25: Architecture Patterns & Trade-offs](../chapter-25-architecture-patterns/README.md) · Next: [Chapter 27: Platform Engineering & Operating Model](../chapter-27-platform-engineering/README.md)
>
> **Before you start:** Finish Ch 25 (and Ch 13, 18 and 20). Needs Python, DuckDB and delta-rs.

## Why this chapter matters
- **Functional requirements say what the platform does. Non-functional requirements (NFRs) say how well:** how big, how fresh, how reliable, how secure, how expensive. Most platform failures are NFR failures: the job works but finishes at 09:30, costs 3× the budget, or exposes a public bucket.
- **NFRs are numbers.** "Fast", "secure" and "cheap" can't be designed or tested. "p95 freshness under 5 minutes", "RPO 15 minutes for payouts" and "₹/1,000 orders under X" can.
- **Architects own the trade-offs between them.** More freshness costs more money. More replicas cost more storage. The job is to make those trade-offs explicit.

## How this chapter is organised
The four roadmap areas are capacity, reliability, security and cost. Each lesson has a lab that measures something rather than asserting it. The labs:
- measure bytes per event before sizing anything;
- fire burn-rate alerts on a simulated incident;
- replicate a bad write to a "second region" and restore it with time travel;
- crypto-shred one customer's data;
- find untagged spend in a billing export.

[project/nfr.py](project/nfr.py) collects the calculators. The mini project turns FoodRun's NFRs into a scorecard of 13 checks, and 6 of them fail on purpose. Outputs from 2026-12-15 are in [project/results/](project/results/).

| File | What you'll learn | Time |
|---|---|---|
| [01-capacity-estimation.md](01-capacity-estimation.md) ⭐⭐ | Measured bytes per event, storage per day and year, Kafka and lake sizing | 45 min |
| [02-throughput-latency-freshness.md](02-throughput-latency-freshness.md) ⭐⭐ | Peak rates, partitions, freshness budgets | 45 min |
| [03-data-layout-for-10x-growth.md](03-data-layout-for-10x-growth.md) ⭐⭐ | Partitioning vs clustering at 1×, 10×, 100× | 45 min |
| [04-sla-slo-sli-error-budgets.md](04-sla-slo-sli-error-budgets.md) ⭐⭐ | SLIs for data, error budgets, burn-rate alerts | 1 hr |
| [05-idempotency-exactly-once-replay-backfill.md](05-idempotency-exactly-once-replay-backfill.md) ⭐⭐ | Reruns, batch ids in commits, backfills | 1 hr |
| [06-disaster-recovery-rpo-rto.md](06-disaster-recovery-rpo-rto.md) ⭐⭐ | RPO and RTO, backup vs replication, tiers | 45 min |
| [07-failure-handling-dlq-retries.md](07-failure-handling-dlq-retries.md) ⭐ | Transient vs poison, backoff with jitter, dead-letter queues | 45 min |
| [08-identity-and-least-privilege.md](08-identity-and-least-privilege.md) ⭐⭐ | SSO, service principals, role design, audit | 45 min |
| [09-network-encryption-secrets.md](09-network-encryption-secrets.md) ⭐⭐ | Private endpoints, customer-managed keys, envelope encryption, secrets | 1 hr |
| [10-data-classification.md](10-data-classification.md) ⭐ | Public, internal, confidential, restricted, PII, and how they drive access | 30 min |
| [11-unit-economics-showback.md](11-unit-economics-showback.md) ⭐⭐ | Tagging, showback and chargeback, cost per order | 45 min |
| [12-cost-levers-and-guardrails.md](12-cost-levers-and-guardrails.md) ⭐⭐ | Storage tiers, right-sizing, spot, serverless, policies | 1 hr |
| [13-mini-project-foodrun-nfr-scorecard.md](13-mini-project-foodrun-nfr-scorecard.md) ⭐⭐ | **Mini project:** FoodRun's NFR spec and scorecard | 2 hrs |
| [14-exercises.md](14-exercises.md) | 20 exercises | |
| [15-solutions.md](15-solutions.md) | Solutions (10 checked by code) | |
| [16-interview-questions.md](16-interview-questions.md) | 35 questions with answers | |
| [17-practice-plan-and-checklist.md](17-practice-plan-and-checklist.md) | 3-week plan and roadmap checklist | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (DuckDB, pandas, delta-rs, cryptography, PyYAML, pytest; no cloud account needed).
2. `./run_labs.sh` runs the 10 labs (about 30 seconds).
3. `./run_local.sh` runs the 9 tests, the scorecard and the checked solutions.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 13: Kafka partitions, retention, delivery semantics | Ch 27: guardrails and policies as code on the platform |
| Ch 14: checkpoints, foreachBatch, exactly-once | Ch 28: putting NFRs in design docs and defending them to stakeholders |
| Ch 18: cloud IAM, networking, cost optimisation | |
| Ch 20: freshness monitors, PII, GDPR, encryption | |
| Ch 22: capacity estimation in system design interviews | |
| Ch 25: decisions and ADRs that these numbers feed | |

## Key references
| Resource | Why |
|---|---|
| [Google SRE book](https://sre.google/sre-book/service-level-objectives/) and [SRE workbook: alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) | SLOs, error budgets, burn-rate alerts |
| [AWS Well-Architected](https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html), [Azure Well-Architected](https://learn.microsoft.com/azure/well-architected/) | Reliability, security and cost pillars |
| [FinOps Foundation framework](https://www.finops.org/framework/) | Showback, chargeback, unit economics |
| [AWS Prescriptive Guidance: disaster recovery](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html) | Backup, pilot light, warm standby, multi-site |
| *Designing Data-Intensive Applications*, chapters 1 and 11 | Reliability, scalability; exactly-once |
| [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) | Secrets handling |
