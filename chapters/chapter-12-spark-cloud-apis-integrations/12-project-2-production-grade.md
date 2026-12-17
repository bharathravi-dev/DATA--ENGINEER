# 12: Project 2: Make the Course Project Production-Grade

> The course's Project 2 is built in class 🎓. The roadmap asks you to take it further so it reads like real work on GitHub and in interviews. This guide is a checklist plus where each piece was taught; the mini projects of Chapters 9–12 are building blocks you can reuse.

## The target
A pipeline that a reviewer can clone, run, test and believe:
```
sources (API + DB + files) → bronze → silver → gold (Delta), incremental, idempotent
+ late/bad data handled + tuned with numbers + tests + CI + README with a diagram
```

## Checklist (from the roadmap) and where it's covered
| Requirement | What "done" looks like | Learn it in |
|---|---|---|
| **Incremental loads, not full refresh** | Watermarks/state per source, overlap window, MERGE; a re-run changes nothing | Ch 12 L07, L11; Ch 7 (MERGE, CDF); Ch 14 (Auto Loader / streaming `availableNow`) |
| **Late and bad data** | Quarantine table with reason column; overlap for late rows; counts of quarantined rows reported | Ch 9 L15 (quarantine), Ch 10 L10 (contract + drift), Ch 12 L07 |
| **Performance tuning with before/after numbers** | A table in the README: wall time, shuffle, spill, cost per run before/after, and what changed | Ch 11 L12 |
| **Unit tests (pytest + chispa)** | Transform functions tested with small DataFrames; `assertDataFrameEqual` (built into PySpark 3.5+) or `chispa` | Ch 2 L16, Ch 9 tests, Ch 12 tests |
| **CI/CD pipeline** | GitHub Actions: lint + tests on every push; deploy job definition on merge | Ch 19 |

## Suggested repo layout
```
foodrun-project-2/
├── README.md                 problem, architecture diagram, how to run, results table, decisions
├── pyproject.toml            package + deps (pyspark, delta-spark, pytest, chispa, ruff)
├── src/foodrun/              ingest_api.py, ingest_jdbc.py, transforms.py, quality.py, state.py, jobs/*.py
├── tests/                    unit tests (pure functions) + a small end-to-end test
├── conf/                     dev.yaml / prod.yaml (paths, table names; no secrets)
├── orchestration/            databricks.yml or job JSON / Airflow DAG
├── docs/                     architecture.png, tuning.md (before/after), runbook.md
└── .github/workflows/ci.yml
```

## The README that gets interviews
1. **One-paragraph problem**: "FoodRun needs daily restaurant revenue with partner ratings; sources are an API and an OLTP database."
2. **Architecture diagram** (draw.io / Excalidraw / Mermaid): sources → bronze/silver/gold → consumers.
3. **How to run** in 3 commands.
4. **Results**: data volumes, runtime, tests passing, the before/after tuning table.
5. **Design decisions and trade-offs**: why MERGE, why overlap, why broadcast, what you'd do at 100× scale.
6. **What I'd improve next**: shows judgement.

## Grading yourself
- [ ] A stranger can run it locally in under 10 minutes.
- [ ] Re-running any day produces identical tables.
- [ ] A bad record never crashes the job and never reaches gold silently.
- [ ] Every number in the README came from a real run (keep the outputs in `results/`, as these chapters do).
- [ ] CI is green and blocks merges when tests fail.

Next: [13: Resume and job-readiness checkpoint](13-resume-checkpoint.md)
