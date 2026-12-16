# SQL for a real Snowflake account (not run here)

These scripts need a Snowflake account. A 30-day trial (signup.snowflake.com, $400 of credits) is enough.
They were written against current documentation but **not executed** in this course's environment, which
has no Snowflake account. Run them in a Snowsight worksheet in order, as ACCOUNTADMIN for `00_setup.sql`
and as `FOODRUN_ENGINEER` after that. Each file says what to look at.

| File | Lesson | What it does |
|---|---|---|
| 00_setup.sql | 01, 07, 08 | Roles, warehouses, database, resource monitor |
| 02_loading.sql | 02 | Stage, file formats, COPY INTO, load history, Snowpipe |
| 05_streams_tasks_dynamic_tables.sql | 05 | Stream + task MERGE pipeline, and the same with a dynamic table |
| 06_performance.sql | 06 | Clustering info, query profile, search optimization, result cache |
| 07_cost.sql | 07 | Metering queries on ACCOUNT_USAGE, warehouse settings |
| 08_rbac_and_policies.sql | 08 | Role hierarchy, masking and row access policies, tags |
| 09_time_travel_clone_sharing.sql | 09 | Time travel, UNDROP, zero-copy clone, secure share |
| 10_mini_project.sql | 13 | The mini project as Snowpipe → stream → task → dynamic table |
| 11_cortex_iceberg.sql | 11 | Cortex AI SQL functions and an Iceberg table |
Clean up at the end: `DROP DATABASE foodrun; DROP WAREHOUSE wh_load; DROP WAREHOUSE wh_transform; DROP WAREHOUSE wh_bi;`
