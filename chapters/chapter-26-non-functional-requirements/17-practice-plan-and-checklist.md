# 17 · Practice Plan and Checklist

> Back to the [chapter README](README.md) · Next: [Chapter 27: Platform Engineering & Operating Model](../chapter-27-platform-engineering/README.md)

## 3-week plan (about 1 hour a day)

| Day | Do | Output |
|---|---|---|
| 1 | Lesson 01 + lab 01 parts 1–2; exercise 1 | Sizing sheet for your Project 1 data |
| 2 | Lesson 02 + lab 01 parts 3–4; exercises 2–3 | A freshness budget for one of your pipelines |
| 3 | Lesson 03 + lab 02; exercise 4 | — |
| 4 | Lesson 04 + lab 03; exercises 5–6 | One SLO with its error budget |
| 5 | Review; interview questions 1–12 | Recorded answers to 3 questions |
| 6 | Lesson 05 + lab 04; exercises 7–8 | Make one of your own jobs idempotent |
| 7 | Lesson 06 + lab 05; exercises 9–10 | A DR tier table for FoodRun |
| 8 | Lesson 07 + lab 06; exercise 11 | — |
| 9 | Lessons 08 and 10 + lab 07; exercise 12 | A role design |
| 10 | Lesson 09 + lab 08; exercises 13–15 | Run gitleaks on your own repos |
| 11 | Review; interview questions 13–30 | — |
| 12 | Lesson 11 + lab 09; exercise 16 | — |
| 13 | Lesson 12 + lab 10; exercises 17–19 | A cluster policy |
| 14–16 | Mini project tasks 1–6 | `mini_project.py --strict` passes |
| 17–18 | Exercise 20; interview questions 31–35 | An NFR section you can reuse in design docs |
| 19–21 | Add an NFR section (scale, freshness, SLO, DR tier, classification, cost) to your portfolio project READMEs | Portfolio upgrade |

## Roadmap checklist (Chapter 26)

### 26.1 Scale and capacity estimation
- [ ] Back-of-the-envelope sizing: events/day × bytes/event → storage per day and per year: lesson 01, lab 01
- [ ] Throughput, latency and freshness targets: lesson 02, lab 01
- [ ] Data layout that survives 10× growth (partitioning, clustering): lesson 03, lab 02

### 26.2 Reliability
- [ ] SLA vs SLO vs SLI for data products: lesson 04, lab 03
- [ ] Idempotency, end-to-end exactly-once, replay and backfill design: lesson 05, lab 04
- [ ] Disaster recovery: RPO, RTO, backups, cross-region copies: lesson 06, lab 05
- [ ] Failure handling: poison messages, dead-letter queues, retries with backoff: lesson 07, lab 06

### 26.3 Security architecture
- [ ] Identity: SSO, service principals, least privilege, role design: lesson 08, lab 07
- [ ] Network: private endpoints, VPC / VNet design, no public storage buckets: lesson 09, lab 08
- [ ] Encryption: customer-managed keys at rest, TLS in transit: lesson 09, lab 08
- [ ] Secrets management, and audit logs of who read what: lessons 08–09, labs 07–08
- [ ] Data classification driving access rules: lesson 10, lab 07

### 26.4 Cost architecture (FinOps)
- [ ] Unit economics: cost per pipeline, per TB, per query, per team: lesson 11, lab 09
- [ ] Tagging, showback and chargeback: lesson 11, lab 09
- [ ] Storage tiers and lifecycle rules; right-sizing; spot vs on-demand; serverless vs provisioned: lesson 12, lab 10
- [ ] Guardrails: budgets, cluster policies, query limits: lessons 11–12, labs 09–10

## You're ready for Chapter 27 when
- [ ] You can size a pipeline aloud with units, including the dominant stream and the hidden multipliers.
- [ ] You can explain an error budget and a burn-rate alert to a non-engineer.
- [ ] You know why replication isn't a backup, and why crypto-shredding needs per-subject keys.
- [ ] `./run_local.sh` passes on your machine.

---

**Next chapter:** [Chapter 27: Platform Engineering & Operating Model](../chapter-27-platform-engineering/README.md)
