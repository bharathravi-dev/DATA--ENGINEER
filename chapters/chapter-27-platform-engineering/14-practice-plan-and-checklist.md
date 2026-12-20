# 14 · Practice Plan and Checklist

> Back to the [chapter README](README.md) · Next: [Chapter 28: Architect Skills Beyond Technology](../chapter-28-architect-skills/README.md)

## 3-week plan (about 1 hour a day)

| Day | Do | Output |
|---|---|---|
| 1 | Lesson 01 + lab 01; read `platform_kit/engine.py` and `cli.py` | — |
| 2 | Exercises 1 and 3 | A readiness item you added, with a passing scaffold |
| 3 | Lesson 02 + lab 02; exercises 4–6 | An environment layout for FoodRun |
| 4 | Lesson 03 + lab 03; read the Rego file | — |
| 5 | Exercise 2; install `opa` and run `opa test policies/` | A new policy rule with a test |
| 6 | Review; interview questions 1–13 | Recorded answers to 3 questions |
| 7 | Lesson 04 + lab 04; exercise 8 | Classify the tests in one of your own projects |
| 8 | Lesson 05 + lab 05; exercises 10 and 12 | — |
| 9 | Lesson 06 + lab 06; exercises 15 and 18 | A one-page multi-cloud ADR |
| 10 | Lesson 07 + lab 07; exercises 16–17 | A wave plan for a migration |
| 11 | Review; interview questions 14–32 | — |
| 12 | Lesson 08 + lab 08; exercises 7 and 9 | A RACI for your team |
| 13 | Lesson 09 + lab 09; exercises 11, 13, 14 | — |
| 14–16 | Mini project tasks 1–5 | `mini_project.py --strict` passes with 4 products |
| 17–18 | Exercises 19–20; interview questions 33–36 | A platform team charter |
| 19–21 | Wrap one of your portfolio pipelines in `platform_kit` (descriptor, ingest.yaml, transform.sql) | Portfolio upgrade |

## Roadmap checklist (Chapter 27)
- [ ] Building an internal data platform: templates, "golden paths", self-serve ingestion: lesson 01, lab 01
- [ ] Environment layout: dev / test / prod, multiple workspaces and cloud accounts: lesson 02, lab 02
- [ ] Infrastructure as code at scale: Terraform modules, policy as code: lesson 03, lab 03
- [ ] Testing pyramid for pipelines: unit → integration → data tests, all in CI/CD: lesson 04, lab 04
- [ ] Metadata, catalog and lineage strategy (Unity Catalog, Purview, OpenLineage): lesson 05, lab 05
- [ ] Multi-cloud and hybrid: when it's worth it and when it isn't: lesson 06, lab 06
- [ ] Migrations: on-prem Hadoop → cloud, warehouse → lakehouse; strangler pattern, parallel run, reconciliation checks: lesson 07, lab 07
- [ ] Governance operating model: data owners, data stewards, review boards: lesson 08, lab 08
- [ ] AI data platform: RAG pipelines at scale, refreshing vector indexes, evaluation, guardrails, LLM cost control: lesson 09, lab 09

## You're ready for Chapter 28 when
- [ ] You can explain the golden path and why its readiness review is code.
- [ ] You can read a Rego rule and say what plan it denies.
- [ ] You can draw the testing pyramid and say which bug each layer catches.
- [ ] You can argue against "multi-cloud to avoid lock-in" with numbers.
- [ ] You can plan a strangler migration with a cutover gate and a rollback.
- [ ] `./run_local.sh` passes on your machine.

---

**Next chapter:** [Chapter 28: Architect Skills Beyond Technology](../chapter-28-architect-skills/README.md)
