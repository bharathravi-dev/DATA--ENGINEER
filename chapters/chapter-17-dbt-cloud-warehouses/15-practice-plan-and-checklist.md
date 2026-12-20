# 15: Practice Plan and Checklist

## 6-day plan (about 2 hours a day)
| Day | Do | Done when |
|---|---|---|
| 1 | Lessons 01–03, labs 01–03, exercises 1–8 | You can compare Snowflake, BigQuery and Redshift cost and pruning without notes |
| 2 | Install dbt (README), lesson 04, lab 04; run `dbt build` yourself and open `target/compiled`; exercises 9–11 | You can explain ref/source and read compiled SQL |
| 3 | Lesson 05, lab 05, exercises 12–14 | You can write an incremental model and name its three classic bugs |
| 4 | Lessons 06–07, labs 06–07, exercises 15–18; `dbt docs generate && dbt docs serve` | You can choose tests per layer and explain snapshots and point-in-time joins |
| 5 | Lessons 08–10, labs 08–10, exercises 19–23 | You can set up dev/CI/prod and explain slim CI and connector blind spots |
| 6 | Lesson 11: `./run_local.sh`, two "make it yours" items, exercise 24, interview questions | You can tell the mini project story, including the bug |

## Roadmap checklist (Chapter 17)
### 17.1 Cloud data warehouses
- [ ] **Snowflake:** architecture, virtual warehouses, micro-partitions, clustering, Time Travel, zero-copy cloning, Streams & Tasks, Snowpipe → [01](01-snowflake.md)
- [ ] **BigQuery:** slots, partitioning and clustering, cost model → [02](02-bigquery.md)
- [ ] **Redshift / Synapse / Microsoft Fabric:** overview → [03](03-redshift-synapse-fabric.md)

### 17.2 dbt (data build tool)
- [ ] Models, sources, `ref()` → [04](04-dbt-models-sources-ref.md)
- [ ] Materializations: view, table, incremental, ephemeral → [05](05-materializations.md)
- [ ] Tests (generic + custom), documentation → [06](06-tests-docs.md)
- [ ] Snapshots (SCD2) → [07](07-snapshots.md)
- [ ] Jinja and macros → [08](08-jinja-macros.md)
- [ ] dbt with Databricks / Snowflake → [09](09-dbt-databricks-snowflake-ci.md)

### 17.3 Ingestion tools (awareness)
- [ ] Fivetran, Airbyte → [10](10-ingestion-tools.md)
- [ ] AWS Glue, Azure Data Factory → [10](10-ingestion-tools.md)

### Extra (architect level)
- [ ] Slim CI with `state:modified+` and `--defer` → [09](09-dbt-databricks-snowflake-ci.md)
- [ ] Incremental vs full-refresh equivalence test → [11](11-mini-project-foodrun-warehouse.md)
- [ ] Warehouse cost modelling → [02](02-bigquery.md), lab 02

---

**Next:** [16: What's New in 2026 (Snowflake and dbt)](16-whats-new-2026.md)
