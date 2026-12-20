# 18: Practice Plan and Checklist

## 3-week plan
| Days | Do | Done when |
|---|---|---|
| 1–2 | Lessons 01–02; `infra/up.sh`; look at topics, connector status, the replication slot | You can explain each container and port |
| 3–4 | Lesson 03; run `app_sim.py` and read raw Debezium messages with the console consumer | You can explain c/u/d/r, before/after and LSN |
| 5–6 | Lessons 04–05; run bronze and the API ingest twice each | Second runs add nothing and duplicate nothing |
| 7–9 | Lesson 06; read `silver.py`; run the unit tests; break the LSN guard and watch a test fail | You can draw the SCD2 staged MERGE from memory |
| 10–11 | Lesson 07; `dbt build`, `dbt docs serve`; exercises 1, 2, 4, 5 | 26 dbt nodes pass; you can explain the point-in-time join |
| 12–13 | Lessons 08–10; `run_demo.sh 7`; open the dashboard | 7 days processed, all checks pass |
| 14–15 | Lesson 09 with real Airflow (`orchestration/README.md`) | `airflow dags test` succeeds for one day |
| 16–17 | Lessons 11–12; `ci/run_ci.sh`; all three drills | You can narrate each drill's output |
| 18–19 | Exercises 3, 6–10 | WAP works; your cloud design fits one page |
| 20–21 | Lessons 13–14; write your README, resume bullets; practise the 2-minute story | You can answer Q1–Q35 out loud |

## Checklist
- [ ] The stack starts with one command and I can explain every service
- [ ] I can read a Debezium event and say what each field is for
- [ ] Bronze keeps raw messages with offsets; reruns don't duplicate
- [ ] The API ingest retries correctly and never skips data after a failure
- [ ] Silver MERGEs are replay-safe and out-of-order safe; I can prove it with the replay drill
- [ ] SCD2 history is correct and facts join to the version valid at order time
- [ ] dbt builds staging and marts with 26 passing nodes, including an incremental model
- [ ] The quality gate reconciles with Postgres and blocks bad days
- [ ] One Airflow DAG runs the platform; retries differ by task; backfill works
- [ ] The dashboard shows business KPIs and today's data-check results
- [ ] CI runs lint, unit tests, dbt parse and the DAG import check
- [ ] I ran all three failure drills and can explain the output
- [ ] I wrote down how I'd run it on one cloud, with a rough cost
- [ ] My README, resume bullets and 2-minute story are ready

---

**Next chapter:** [Chapter 32: Snowflake for Data Engineers](../chapter-32-snowflake/README.md)
