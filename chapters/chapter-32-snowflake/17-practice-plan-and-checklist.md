# 17: Practice Plan and Checklist

## 2-week plan
| Days | Do | Done when |
|---|---|---|
| 1–2 | Lessons 01–02; run `python common.py` and lab 02; read `snowflake_sql/00_setup.sql` | You can draw the three layers and explain why the second COPY loads 0 files |
| 3–4 | Lessons 03–04; labs 03 and 04; exercises 1, 3, 4 | You can write FLATTEN + QUALIFY + MERGE from memory |
| 5 | Lesson 05; lab 05; exercise 9 | You can say when a stream is consumed and pick stream+task vs dynamic table |
| 6–7 | Lessons 06–07; labs 06 and 07; exercises 5, 7, 10 | You can explain 4 vs 200 partitions scanned and the XS-vs-M result |
| 8 | Lesson 08; lab 08; exercise 6 | Your FINANCE role passes the solution check |
| 9 | Lessons 09–11; lab 09 (Snowpark) | You can explain clone, time travel, sharing and Iceberg in one minute each |
| 10 | Lesson 12; write your own one-paragraph "Snowflake vs Databricks vs BigQuery" for FoodRun | You can defend a choice and name the trade-off |
| 11–12 | Mini project (lesson 13) and exercise 8 | `run_local.sh` passes; acceptance checklist done |
| 13 | (Optional, trial account) `snowflake_sql/00`–`11`, exercises 11–12 | Same numbers on real Snowflake; trial cleaned up |
| 14 | Interview questions 1–35 aloud, rapid fire table | You can answer Q12, Q15, Q21 and Q35 in 2 minutes each |

## Roadmap checklist
- [ ] I can explain storage, compute and cloud services, and micro-partitions
- [ ] I can load files with stages and COPY INTO, rerun safely, and handle bad rows
- [ ] I can choose between COPY, Snowpipe, Snowpipe Streaming and Openflow
- [ ] I can query JSON with VARIANT paths and FLATTEN without losing rows
- [ ] I can write QUALIFY, an idempotent MERGE and SCD2
- [ ] I can build a stream + task pipeline and the same with a dynamic table
- [ ] I can read pruning in a Query Profile and decide on a clustering key
- [ ] I can estimate and cut cost: sizes, auto-suspend, multi-cluster, resource monitors
- [ ] I can design a role hierarchy with row access and masking policies
- [ ] I can use time travel, UNDROP, zero-copy clones and secure shares
- [ ] I can write a Snowpark DataFrame job and see the SQL it generates
- [ ] I can name the 2025–2026 features (Cortex AI functions, Iceberg tables, Openflow) and when they help
- [ ] I can compare Snowflake, Databricks and BigQuery for a given team
- [ ] I finished the mini project and can describe it as a resume bullet
- [ ] (Optional) I ran the trial-account scripts and cleaned up the trial

---

**Next chapter:** [Chapter 33: Google Cloud (GCP) Deep Dive](../chapter-33-gcp-deep-dive/README.md)
