# 16 · Practice Plan and Checklist

> Back to the [chapter README](README.md) · Next: [Chapter 26: Non-functional Requirements](../chapter-26-non-functional-requirements/README.md)

Read Part G lightly now and properly once you're working as a data engineer (see the roadmap's "being honest about the architect step"). The plan below is for the proper pass.

## 3-week plan (about 1 hour a day)

| Day | Do | Output |
|---|---|---|
| 1 | Lesson 01 + lab 01 | Explain lambda vs kappa out loud in 2 minutes |
| 2 | Lesson 02 + lab 02; exercise 3–4 | A layer registry for your own project |
| 3 | Lesson 03 + lab 03; exercise 5 | One data product descriptor that passes policy |
| 4 | Lesson 04 + lab 04; exercise 7 | — |
| 5 | Review week 1; interview questions 1–14 | Recorded answers to 3 questions |
| 6 | Lesson 05 + lab 05; exercise 8 | — |
| 7 | Lesson 06 + lab 06; exercise 9 | — |
| 8 | Lesson 07 + lab 07; exercises 10, 17 | A TCO sheet with your own salary numbers |
| 9 | Lesson 08 + lab 08; exercises 11–12 | Your first real ADR |
| 10 | Review week 2; interview questions 15–29 | — |
| 11 | Lesson 09 + lab 09; exercise 13 | — |
| 12 | Lesson 10 + lab 10; exercise 14 | A contract for your project's main table |
| 13 | Lesson 11 + lab 11; exercises 15–16, 18 | — |
| 14–15 | Mini project tasks 1–5 | A consistent decision pack |
| 16–17 | Exercises 19–20; interview questions 30–40 | A 5-minute FoodRun platform pitch |
| 18–21 | Write ADRs for your Project 1 and Project 2 decisions (roadmap practice ladder, step 1) | 3–5 ADRs in your portfolio repos |

## Roadmap checklist (Chapter 25)

### 25.1 Reference architectures
- [ ] Lambda vs Kappa vs lakehouse (batch and streaming on one platform): lesson 01, lab 01
- [ ] Medallion at company scale: who owns each layer, and the SLA for each layer: lesson 02, lab 02
- [ ] Data mesh: domain ownership, data as a product, self-serve platform, federated governance: lesson 03, lab 03
- [ ] Data fabric (concept), and how it differs from data mesh: lesson 03
- [ ] Event-driven architecture; event sourcing and CQRS (awareness): lesson 04, lab 04
- [ ] Central vs hub-and-spoke vs federated data teams: lesson 03

### 25.2 Choosing technology
- [ ] Warehouse vs lakehouse vs both: lesson 05
- [ ] Delta vs Iceberg vs Hudi; open formats and avoiding vendor lock-in: lesson 05, lab 05
- [ ] Batch vs micro-batch vs record-at-a-time (Spark Structured Streaming vs Flink): lesson 06, lab 06
- [ ] Real-time analytics stores: ClickHouse, Druid, Pinot: lesson 06, lab 06
- [ ] Build vs buy; managed vs self-hosted: lesson 07, lab 07
- [ ] The right database for each job (polyglot persistence): lesson 07
- [ ] Architecture Decision Records: lesson 08, lab 08, `adr.py`

### 25.3 Serving and sharing data
- [ ] Semantic layer / metrics layer: lesson 09, lab 09
- [ ] Data contracts between producer and consumer teams: lesson 10, lab 10
- [ ] Sharing data with other companies: lesson 11
- [ ] Reverse ETL, APIs over data, feature serving for ML: lesson 11, lab 11

## You're ready for Chapter 26 when
- [ ] You can draw lambda, kappa and lakehouse from memory and say which one FoodRun uses and why.
- [ ] You've written at least one ADR with a real "Negative" section and a review trigger.
- [ ] You can explain why a close decision score means "measure", not "pick".
- [ ] `./run_local.sh` passes on your machine.

---

**Next chapter:** [Chapter 26: Non-functional Requirements](../chapter-26-non-functional-requirements/README.md)
