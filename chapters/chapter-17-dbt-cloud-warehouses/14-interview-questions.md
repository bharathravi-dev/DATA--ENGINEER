# 14: Interview Questions

> Answer out loud in 1–2 minutes each, then check the lesson. ⭐ = asked very often.

## Cloud warehouses
1. ⭐ Explain Snowflake's architecture. Why does separating storage and compute matter? → [01](01-snowflake.md)
2. ⭐ What are micro-partitions, and when would you define a clustering key? When would you not? → [01](01-snowflake.md)
3. How do Time Travel and zero-copy cloning work, and how would you use them in CI? → [01](01-snowflake.md), [09](09-dbt-databricks-snowflake-ci.md)
4. Streams and Tasks vs Dynamic Tables vs dbt: when would you use each? → [01](01-snowflake.md)
5. ⭐ How does BigQuery charge, and how do you control cost? → [02](02-bigquery.md)
6. Partitioning vs clustering in BigQuery. → [02](02-bigquery.md)
7. A Snowflake bill doubled this month. How do you investigate? → [01](01-snowflake.md)
8. Redshift distribution styles and sort keys: how do you choose? → [03](03-redshift-synapse-fabric.md)
9. What is Microsoft Fabric and how does OneLake relate to Delta Lake? → [03](03-redshift-synapse-fabric.md)
10. How would you migrate 300 SQL views from Redshift to Snowflake safely? → [03](03-redshift-synapse-fabric.md)

## dbt
11. ⭐ What is dbt and where does it fit in ELT? What does it not do? → [04](04-dbt-models-sources-ref.md)
12. ⭐ What do `ref()` and `source()` do? Why never hard-code table names? → [04](04-dbt-models-sources-ref.md)
13. How do you structure a dbt project (layers, naming)? → [04](04-dbt-models-sources-ref.md)
14. ⭐ Compare view, table, incremental and ephemeral. → [05](05-materializations.md)
15. ⭐ How does an incremental model work? What goes wrong with them? → [05](05-materializations.md), [11](11-mini-project-foodrun-warehouse.md)
16. Incremental strategies: append, merge, delete+insert, insert_overwrite, microbatch. → [05](05-materializations.md)
17. ⭐ What kinds of tests does dbt have? Which tests do you put where? → [06](06-tests-docs.md)
18. Data tests vs unit tests vs model contracts. → [06](06-tests-docs.md)
19. ⭐ What is a snapshot? Timestamp vs check strategy? → [07](07-snapshots.md)
20. How do you attribute facts to the dimension version valid at the time? → [07](07-snapshots.md)
21. Give an example of a useful macro. When is Jinja too much? → [08](08-jinja-macros.md)
22. ⭐ How do you set up dev / CI / prod for dbt? What is slim CI? → [09](09-dbt-databricks-snowflake-ci.md)
23. How do you run dbt in production and what happens when a test fails? → [09](09-dbt-databricks-snowflake-ci.md)

## Ingestion and design
24. ⭐ Fivetran vs Airbyte vs building your own. → [10](10-ingestion-tools.md)
25. What can a cursor-based incremental sync miss? How do you fix it? → [10](10-ingestion-tools.md)
26. ⭐ Design the modern data stack for a company like FoodRun. → [13 solution 24](13-solutions.md)

## Rapid fire
- Snowflake warehouse size step? *Each size doubles credits/hour (XS 1, S 2, M 4 ...).*
- Snowflake minimum billing when a warehouse resumes? *60 seconds, then per second.*
- Default Time Travel? *1 day (up to 90 on Enterprise), then 7 days Fail-safe.*
- BigQuery on-demand unit? *Bytes scanned (TiB).*
- Max BigQuery clustering columns? *4.*
- `dbt build` vs `dbt run`? *build = seeds, snapshots, models and tests in DAG order, skipping children of failures.*
- `{{ this }}`? *The relation of the model being built.*
- `is_incremental()` false when? *First run, `--full-refresh`, or the table doesn't exist / isn't incremental.*
- Ephemeral model in the warehouse? *Doesn't exist; it's a CTE.*
- Where do failing test rows go? *Nowhere, unless `store_failures` is on.*
- `--defer`? *Resolve refs to unbuilt models from another environment's manifest (prod).*
- `state:modified+`? *Changed nodes vs a saved manifest, and their descendants.*
- What does a snapshot not capture? *Changes between two runs, and (by default) hard deletes.*
- Fivetran pricing unit? *Monthly active rows ⚠️ VERIFY.*

---

**Next:** [15: Practice Plan and Checklist](15-practice-plan-and-checklist.md)
