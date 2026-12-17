# 13: Resume and Job-Readiness Checkpoint (Roadmap Part D)

> 🎓 The instructor covers the resume between Phase 2 and Phase 3. This page turns the roadmap's checklist into concrete steps, using the work in this repository as material.

## 1. Bullet format: action + technology + measurable result
| Weak | Strong |
|---|---|
| "Worked on Spark jobs" | "Tuned a daily Spark revenue job (4M orders/day): fixed skewed sort-merge join with broadcast + AQE, cutting runtime 4.7× and shuffle from 47 MB to 123 KB" |
| "Built ETL pipelines" | "Built incremental API + JDBC ingestion into Delta Lake with watermark/overlap and idempotent MERGE; re-runs change zero rows, outputs reconciled to source" |
| "Used Kafka" | (Don't list it until Ch 13–14 are done and you can explain consumer groups and exactly-once) |

Rules: start with a verb, name the technology, give a number (volume, time, cost, % improvement, errors avoided), and only claim what you can explain in depth for 10 minutes. Numbers from these chapters' projects are real; scale claims to what you actually ran.

## 2. Honest framing of prior IT experience
- Pull out the data-shaped parts of past roles: SQL you wrote, reports, migrations, batch scripts, production support of data flows, performance fixes.
- Describe them truthfully; **background verification is standard** in India (employment dates, titles, sometimes payslips). Inflated titles or invented projects get offers withdrawn.
- Personal projects are fine to list as projects ("Personal project: ..."), not as employment.

## 3. GitHub
- [ ] Pin 3–4 repos: Project 2, one streaming project (after Ch 14), one dbt/warehouse project (after Ch 17), and this notes repo.
- [ ] Each pinned repo: README with diagram, how to run, results, decisions.
- [ ] Clean history, no secrets (run a secret scanner), `.gitignore` for data and venvs.

## 4. LinkedIn
- [ ] Headline: "Data Engineer | Spark, Delta Lake, Databricks, SQL, Python | Building incremental lakehouse pipelines".
- [ ] Skills section matches the job descriptions you target.
- [ ] One post per project: problem, diagram, one lesson learned, link to the repo.

## 5. Certification before applying
Pick one that matches your target jobs (see the roadmap's Certifications section), e.g. Databricks Certified Data Engineer Associate for Spark/Databricks roles, or the cloud provider's data engineering certification ⚠️ VERIFY current exam names and syllabus.

## 6. One-page resume
- [ ] Summary (2 lines), Skills (grouped: Languages, Big Data, Cloud, Tools), Experience, Projects, Certifications, Education.
- [ ] Mirror the keywords of each job description you apply to (ATS filters), but only where true.
- [ ] PDF, one page, no photos/tables that break ATS parsing.

## Self-check
- [ ] I can tell the Ch 11 tuning story and the Ch 12 incremental-load story in 2 minutes each, with numbers.
- [ ] Every line on my resume survives "tell me more about that".

Next: [14: Exercises](14-exercises.md)
