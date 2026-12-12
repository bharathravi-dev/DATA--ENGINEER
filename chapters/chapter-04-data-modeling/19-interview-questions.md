# 19: Interview Questions: Data Modeling & Warehousing

> **60 questions** that come up in data engineering interviews, from screening rounds to senior design rounds. Each question has the answer an interviewer wants to hear, kept short enough to say out loud.
> Difficulty: 🟢 basic · 🟡 intermediate · 🔴 senior. The file in brackets has the full explanation.
> **How to practise:** cover the answer, say yours out loud in under a minute, then compare. For 🔴 questions, also say one trade-off and one example from the [project](15-case-study-ecommerce-warehouse.md).

**Contents:** [Fundamentals](#a-fundamentals-q1q10) · [Dimensional modeling](#b-dimensional-modeling-q11q22) · [SCDs](#c-slowly-changing-dimensions-q23q32) · [Advanced patterns](#d-advanced-patterns-q33q40) · [Architecture & modern modeling](#e-architecture--modern-modeling-q41q50) · [Performance, quality & scenarios](#f-performance-quality--scenarios-q51q60)

---

## A. Fundamentals (Q1–Q10)

**Q1 🟢 What is data modeling, and why does a data engineer need it?** *(01)*
Deciding how data is structured: which entities and tables exist, their keys, relationships and grain, and how history is kept. Without a model, every analyst joins raw tables differently and gets different numbers. A good model makes the correct query the easy query, and makes the pipeline's job (loading, testing, backfilling) well defined.

**Q2 🟢 Conceptual vs logical vs physical model?** *(01)*
Conceptual: the business entities and relationships, with no attributes or types (for stakeholders). Logical: all attributes, keys and relationships, normalised or dimensional, but independent of any database. Physical: the real tables in a specific engine, with data types, partitioning or clustering, indexes and constraints.

**Q3 🟢 OLTP vs OLAP?** *(01, 03)*
OLTP runs the business: many small reads and writes of single rows, normalised (3NF), row storage, and current state. OLAP analyses the business: few large scans and aggregations, denormalised (star schemas), columnar storage, and history. You model them differently because the workloads are opposite.

**Q4 🟢 Explain 1NF, 2NF and 3NF.** *(02)*
1NF: atomic values and no repeating groups. 2NF: 1NF, and every non-key column depends on the **whole** key (no partial dependency on part of a composite key). 3NF: 2NF, and no non-key column depends on another non-key column (no transitive dependency). In short: "the key, the whole key, and nothing but the key."

**Q5 🟡 What anomalies does normalization prevent?** *(02)*
Update anomalies (one fact stored in many rows, so updates can miss some), insert anomalies (you can't record a fact without an unrelated one, such as a course with no students), and delete anomalies (deleting one fact loses another, such as removing the last enrollment loses the course).

**Q6 🟡 What is BCNF, and when does 3NF fall short?** *(02)*
In BCNF, every determinant is a candidate key. 3NF can still allow anomalies when there are overlapping candidate keys, for example `(student, subject) → teacher` and `teacher → subject`. In practice, 3NF is the usual target for OLTP; BCNF matters when that pattern appears.

**Q7 🟢 Why do warehouses denormalize?** *(01, 04)*
Analytical queries scan and aggregate many rows. Fewer joins make queries simpler and faster, columnar storage compresses repeated values well, and storage is cheap. The redundancy risks of normalization matter less because the warehouse is loaded by controlled pipelines, not by user transactions.

**Q8 🟢 Data warehouse vs data lake vs lakehouse?** *(03)*
Warehouse: structured, schema-on-write, SQL, governed, but closed storage and costly for raw or unstructured data. Lake: cheap object storage of any file in any format, schema-on-read, but without transactions it can turn into a "data swamp". Lakehouse: open table formats (Delta, Iceberg) on the lake add ACID transactions, schema enforcement, time travel and fast SQL, so one copy of the data serves BI and ML.

**Q9 🟢 ETL vs ELT?** *(03)*
ETL transforms before loading (on a separate engine; common when warehouse compute was expensive). ELT loads raw data first, then transforms inside the warehouse or lakehouse with SQL or Spark. ELT is the modern default: the raw data is kept for reprocessing, compute scales, and transformations are version-controlled code (dbt, Databricks).

**Q10 🟡 Inmon vs Kimball?** *(03)*
Inmon: build an enterprise-wide, normalised (3NF) integrated warehouse first, then derive data marts from it (top-down; consistent but slow to deliver). Kimball: build dimensional star schemas process by process, linked by conformed dimensions through the bus matrix (bottom-up; fast value). Most modern lakehouses blend them: an integrated Silver layer (Inmon-like) and Kimball stars in Gold.

## B. Dimensional modeling (Q11–Q22)

**Q11 🟢 What are fact and dimension tables?** *(04)*
Facts record measurable events at a declared grain (an order line, a payment), with numeric measures and foreign keys. Dimensions hold the descriptive context used to filter and group (who, what, where, when). Facts are long and narrow; dimensions are short and wide.

**Q12 🟢 What is the grain, and why declare it first?** *(04)*
The grain is exactly what one fact row represents, for example "one row per order line". Declaring it first decides which dimensions and measures are allowed. Mixing grains (order totals on line rows) causes double counting. Choose the most **atomic** grain the source supports, because you can always aggregate up but never drill below the grain.

**Q13 🟢 Kimball's four-step design process?** *(04)*
1) Choose the business process. 2) Declare the grain. 3) Identify the dimensions. 4) Identify the facts (measures). The order matters: the grain comes before dimensions and measures.

**Q14 🟢 Star vs snowflake schema?** *(04)*
Star: each dimension is one denormalised table joined directly to the fact. Snowflake: dimensions are normalised into sub-tables (product → category → department). A star has fewer joins and is easier for BI users, so it is the usual default; snowflaking saves little storage in columnar engines and adds joins. Snowflake only for large shared hierarchies or for outriggers.

**Q15 🟡 What is a conformed dimension, and what is the bus matrix?** *(04)*
A conformed dimension has the same keys, attributes and meaning in every fact table that uses it (one `dim_customer`, one `dim_date`). That lets you "drill across", combining sales and returns by product and month. The bus matrix is a grid of business processes (rows) × conformed dimensions (columns); it plans the warehouse and shows which facts can be compared.

**Q16 🟢 Name the fact table types.** *(05)*
Transaction (one row per event; the most common), periodic snapshot (state at regular intervals, such as a daily account balance), accumulating snapshot (one row per process instance, updated as milestones happen, such as order → shipped → delivered), and factless (events or coverage with no measures, such as attendance).

**Q17 🟡 Additive vs semi-additive vs non-additive measures?** *(05)*
Additive: can be summed across every dimension (revenue, quantity). Semi-additive: can be summed across some dimensions but not time (account balances, inventory on hand; use the period-end value or an average over time). Non-additive: can't be summed at all (ratios, percentages, unit prices, distinct counts); store the additive parts (clicks and impressions) and compute the ratio after aggregating.

**Q18 🟡 When would you use an accumulating snapshot?** *(05)*
For a process with a defined start, an end, and known milestones, when people ask about durations between stages and the current stage: order fulfilment, loan applications, insurance claims, hiring pipelines. It has one row per process instance with one date key per milestone, and it is **updated** as the process progresses, unlike insert-only transaction facts.

**Q19 🟢 Why use surrogate keys instead of natural keys?** *(06)*
They are independent of source systems (ids can change, be reused, or clash when merging sources), they enable SCD2 (one surrogate key per **version** of a customer), they allow unknown and inferred members (`-1`), and integer keys make joins compact and fast. The natural key stays in the dimension as an attribute for lookups.

**Q20 🟡 Sequence vs hash surrogate keys?** *(06, 11)*
Sequence or identity keys: compact integers, but they need a lookup against the dimension to find the key, and serialised generation in distributed systems. Hash keys (such as `xxhash64(id, valid_from)` or MD5): deterministic, so they can be computed in parallel and in fact pipelines without a lookup, and they are reproducible across environments; but they are wider, have a (tiny) collision risk, and are less readable. Lakehouses often prefer hash keys, while classic warehouses use sequences.

**Q21 🟢 Why have a date dimension instead of using the date column?** *(06)*
It stores attributes you'd otherwise recompute and get wrong in every query: fiscal year and quarter (an April–March fiscal year in India), holidays, weekday/weekend, week numbers, and business-day flags. It is also a conformed dimension shared by all facts, and with role-playing it serves order date, ship date and others.

**Q22 🟡 Explain role-playing, junk and degenerate dimensions.** *(06)*
Role-playing: one physical dimension used in several roles in the same fact (dim_date as order date and ship date; dim_airport as origin and destination), via views or aliases. Junk: low-cardinality flags and indicators combined into one small dimension (payment type × gift flag × device) instead of cluttering the fact. Degenerate: a dimension key with no attributes of its own stored directly in the fact, usually the transaction number (order_id).

## C. Slowly changing dimensions (Q23–Q32)

**Q23 🟢 What is an SCD? Explain Types 0, 1, 2 and 3.** *(07)*
A slowly changing dimension is one whose attributes change occasionally. Type 0: never changes (the original value, such as date of birth). Type 1: overwrite, with no history (typo fixes). Type 2: add a new row per change, with validity dates and a current flag (full history). Type 3: add a "previous value" column (only one level of history, for comparing before and after).

**Q24 🟡 What do Types 4, 6 and 7 add?** *(07)*
Type 4: keep the current state in the main dimension, and history in a separate history table (or move fast-changing attributes into a mini-dimension). Type 6 (1+2+3): SCD2 rows plus a "current value" column overwritten on all versions, so both as-was and as-is are on every row. Type 7: the fact carries both the version surrogate key and the durable natural key, so you can join for as-was or as-is.

**Q25 🟡 Walk through an SCD2 load.** *(07)*
1) Stage the incoming records. 2) Compare them with the current version on the tracked attributes (`IS DISTINCT FROM` or a hash_diff). 3) Expire the changed current rows (set valid_to and is_current = false). 4) Insert new versions for changed and brand-new keys. 5) Apply Type 1 updates for untracked attributes. Run it in one transaction (or one MERGE) so readers never see a half-applied state, and make it idempotent so a rerun changes nothing.

**Q26 🟡 How does a single MERGE do SCD2 when one source row must both update and insert?** *(07)*
The "UNION trick": the source is the changed rows twice: once with the real merge key (matching the current row, so `WHEN MATCHED` expires it) and once with a NULL merge key (so it never matches, and `WHEN NOT MATCHED` inserts the new version). New customers appear only once, with a NULL key, and are inserted. On Databricks, `APPLY CHANGES`/`AUTO CDC ... STORED AS SCD TYPE 2` handles this automatically.

**Q27 🟢 Why use half-open intervals `[valid_from, valid_to)`?** *(07)*
With `valid_from <= d < valid_to`, consecutive versions share the boundary date without overlapping or leaving gaps, so every date maps to exactly one version. Closed intervals (`BETWEEN`) need `valid_to = next_from − 1 day`, break for timestamps, and double match on the boundary when someone gets it wrong.

**Q28 🟡 How do you join a fact to an SCD2 dimension?** *(07)*
At load time, look up the version valid on the fact's event date: `dim.natural_key = src.key AND src.event_date >= dim.valid_from AND src.event_date < dim.valid_to`, and store that surrogate key in the fact. Queries then just join on the surrogate key and get "as was". For "as is", join that version to the current version of the same natural key (or use a Type 6/7 column).

**Q29 🟡 What goes wrong if a fact joins an SCD2 dimension on the natural key?** *(07)*
Each fact row matches **every** version of that customer, so measures are multiplied (fan-out), and you can't tell which version applied. Totals stop reconciling with the source. Always join on the version surrogate key, or add the validity-date condition.

**Q30 🟡 How do you handle a late-arriving dimension change (it happened in the past)?** *(07)*
Insert the version in the right place in the history: shorten the version that was current at that time, insert the new one between, and fix the next version's boundary. Then re-point the facts whose event dates fall into the changed period (a point-in-time re-lookup). Often the simplest robust approach is to rebuild that key's history from the full change log with `LAG`/`LEAD`.

**Q31 🟢 Which attributes get Type 2?** *(07)*
Only those where the business needs reporting as of the time of the event: region or city, segment, sales territory, product category, price tier, employee department. Corrections, names and contact details are usually Type 1. Every Type 2 attribute multiplies rows, so choose deliberately, per attribute, with the business.

**Q32 🔴 A customer attribute changes daily (credit score). What do you do?** *(07, 08)*
SCD2 on it would explode the dimension. Options: band it (credit-score bands change far less often) and move it to a **mini-dimension** (`dim_customer_profile`) referenced directly by the fact; keep the raw daily values in a periodic snapshot fact (customer × day); or keep it as a measure on the facts. Keep the slowly changing attributes in the main SCD2 dimension.

## D. Advanced patterns (Q33–Q40)

**Q33 🟡 How do you model a many-to-many between a fact and a dimension?** *(08)*
A bridge table: for example a patient visit with several diagnoses → `bridge_visit_diagnosis(visit_key, diagnosis_key, weight)`. Weighting factors that sum to 1 per group give "allocated" totals that reconcile; an unweighted join gives "impact" totals (visits involving diagnosis X), which double count across diagnoses. Say which one the report shows.

**Q34 🟡 How do you model a ragged or variable-depth hierarchy (org chart, chart of accounts)?** *(08)*
Flatten it into fixed level columns if the depth is small and stable. Otherwise use a **closure table** (every ancestor–descendant pair with its depth), built with a recursive CTE. "Everything under manager X" becomes a simple join on `ancestor = X`, with no recursion at query time. A parent-child column is fine for storage but slow for rollups.

**Q35 🟡 What is an inferred member (early-arriving fact)?** *(08)*
When a fact arrives before its dimension row (an order for a customer not yet in the CRM feed), insert a placeholder dimension row with the natural key, an `is_inferred` flag and "Unknown" attributes, and point the fact at it. When the real record arrives, update that row in place (Type 1 the first time) and clear the flag. That way facts are never dropped and the totals reconcile.

**Q36 🟢 Unknown member vs inferred member?** *(06, 08)*
The unknown member (key `-1`) is a single row for "no value or can't be identified" (a missing or NULL key). An inferred member is a real natural key whose details haven't arrived yet; it gets its own row that is completed later. Both keep fact foreign keys NOT NULL and inner joins safe.

**Q37 🟡 How do you allocate an order-level amount (shipping, discount) to lines?** *(08)*
Spread it proportionally to the line amount (or quantity, or weight) with window functions: `amount × line_value / SUM(line_value) OVER (PARTITION BY order_id)`. Put the rounding remainder on one line so the allocations sum exactly to the header, and test that they do. Alternatively, keep a separate order-grain fact if lines don't need the amount.

**Q38 🟡 When would you build aggregate tables?** *(08, 13)*
When dashboards repeatedly query a coarse grain (day × store) over a huge atomic fact, and caching or clustering aren't enough. Keep them consistent with the base fact (built from it, with reconciliation tests), refresh them incrementally, and keep the atomic fact as the source of truth. Materialized views or semantic-layer caches can do the same job.

**Q39 🟡 What is Data Vault 2.0?** *(09)*
An integration-layer modeling method: **hubs** (unique business keys), **links** (relationships between hubs), and **satellites** (descriptive attributes with history, on hubs or links). It is insert-only, using hash keys and hash_diff for change detection, with load timestamp and record source on every row. It is good for many changing sources, auditability and parallel loading; it is not for direct BI use, so you build star schemas (often via PIT and bridge tables) on top.

**Q40 🔴 When would you choose Data Vault over going straight to a star schema?** *(09)*
Many source systems with conflicting keys, frequent source changes, strict audit and lineage requirements (banking, insurance, healthcare), and a large team loading in parallel. Its cost is many more tables and joins, and the need for an extra presentation layer. For a few stable sources, a staging layer plus a Kimball star (with a medallion Silver layer) is simpler and enough.

## E. Architecture & modern modeling (Q41–Q50)

**Q41 🟢 Explain the medallion architecture.** *(03, 11)*
Bronze: raw data as ingested (append-only, plus ingestion metadata, replayable). Silver: cleaned, typed, deduplicated and conformed entities (often 3NF or close to the source, plus SCD2 history). Gold: business-ready models: star schemas, aggregates and feature tables. It maps onto Kimball: Gold is where dimensional modeling lives.

**Q42 🟡 What is One Big Table (OBT)? Pros and cons?** *(10)*
A fully denormalised wide table with all dimension attributes copied onto each fact row. Pros: no joins, simple for analysts and BI, fast on columnar engines. Cons: attribute changes require rewrites, history handling is hard, data is duplicated across many OBTs, and definitions drift between them. Best practice: build OBTs **from** a star schema as a presentation layer, not instead of one.

**Q43 🟡 How do you structure a dbt project?** *(10)*
Staging (`stg_`, one per source table: rename, cast, light cleaning, no joins), intermediate (`int_`, reusable joins and business logic), and marts (`dim_`, `fct_`, by domain). Use snapshots for SCD2, sources with freshness checks, and tests (unique, not_null, relationships, accepted_values) on keys. Choose materializations: views for staging, incremental for large facts.

**Q44 🟡 What is a semantic layer, and why does it matter?** *(10)*
A single place that defines metrics (revenue, active users) and their joins and dimensions once, for example dbt's semantic layer, Databricks metric views, or LookML. Every BI tool and AI agent then gets the same numbers instead of each dashboard re-implementing "revenue". It complements the dimensional model rather than replacing it.

**Q45 🟡 How does dimensional modeling change on Databricks or a lakehouse?** *(11)*
The concepts stay the same; the physical design changes: Delta tables; identity or hash keys; PK/FK constraints are informational (not enforced), so they must be tested; `MERGE` for SCD and upserts, `REPLACE WHERE` for reloading slices; liquid clustering instead of indexes; CDF and streaming tables for incremental pipelines; and Unity Catalog for governance, lineage and masking.

**Q46 🟡 Are primary keys enforced in Delta Lake? Then why declare them?** *(11)*
No. PRIMARY KEY and FOREIGN KEY constraints are informational (only NOT NULL and CHECK are enforced). Declare them anyway: they document the model, BI tools and the optimizer use them (`RELY` enables join elimination), and lineage tools read them. Back them with tests for uniqueness and orphans.

**Q47 🟡 How do you model for Cassandra or DynamoDB compared with a warehouse?** *(12)*
Query-first: list the access patterns, then design one table per query, with the partition key chosen for even distribution and the clustering key for sort order. Denormalise and duplicate data across tables; there are no joins. Bound the partition size (time bucketing). A relational or warehouse model is entity-first and query-flexible; NoSQL is query-specific.

**Q48 🟢 Embed vs reference in a document database?** *(12)*
Embed when the child data is read with the parent, is bounded in size and is owned by it (order lines in an order). Reference when it is unbounded (comments on a viral post), shared by many parents, or updated independently. Document size limits and write amplification are the deciding constraints.

**Q49 🔴 How would you model a lakehouse table for CDC from an OLTP database?** *(07, 11)*
Bronze: append the raw change events (op type, LSN or sequence, timestamps). Silver: apply them with `MERGE` (or `APPLY CHANGES`/`AUTO CDC`) ordered by the sequence column, handling deletes and out-of-order events, to keep the current state (SCD1) and/or the history (SCD2). Gold: build dimensions and facts from Silver. Dedupe by key + sequence, and make each step idempotent.

**Q50 🔴 How do you design for both batch history and near-real-time dashboards?** *(11, 13)*
One model with two refresh paths: a streaming pipeline (Kafka → Bronze → Silver, with watermarks) updating a small "today" fact or a materialized aggregate, and batch jobs that rebuild and reconcile the full history (late data, corrections). Both share conformed dimensions and the same definitions, ideally in a semantic layer, so the real-time and the historical numbers match after reconciliation.

## F. Performance, quality & scenarios (Q51–Q60)

**Q51 🟡 How do you choose partitioning or clustering for a fact table?** *(13)*
Base it on the most common filter, usually the date. Partition only on low-cardinality columns with large partitions (around 1 GB or more per partition; never on ids). On Delta, prefer liquid clustering on the date plus one or two frequent filters or join keys. On Redshift, choose distribution keys for big joins (`DISTSTYLE ALL` for small dimensions) and sort keys for range filters.

**Q52 🟡 A star-schema query is slow. How do you troubleshoot?** *(13)*
Check the plan: is it pruning on date (filter on the dimension attribute versus the fact key)? Look for data skew in the join keys, fan-out from a bad join (an SCD2 natural-key join), too many small files, missing statistics, and whether a broadcast join is used for small dimensions. Fixes: clustering, compaction, aggregates, or pushing filters onto the fact's date key.

**Q53 🟢 How do you test a dimensional model?** *(14)*
Grain uniqueness (the PK columns are unique), not-null foreign keys, referential integrity (no orphans, or orphans pointing to `-1`), SCD2 integrity (one current version, no overlaps or gaps), accepted values, reconciliation against the source (row counts and sums), and freshness. Run them in the pipeline and fail it on a breach, like `06_tests.sql` in the project.

**Q54 🟡 What is a data contract?** *(14)*
An agreement between a data producer and consumers about a dataset: schema and types, semantics, quality rules (not null, uniqueness, ranges), freshness SLA, ownership, and how changes are versioned and announced. It is enforced in CI and pipelines (schema checks, tests), so a source team can't silently break downstream models.

**Q55 🟢 Naming conventions you'd use in a warehouse?** *(14)*
Prefixes by type (`dim_`, `fct_` or `fact_`, `stg_`, `int_`, `agg_`), snake_case, singular or plural used consistently, `_key` for surrogate keys and `_id` for natural keys, `_at` for timestamps and `_date` for dates, `is_`/`has_` for booleans, and units in names where ambiguous (`amount_inr`, `duration_sec`). Write the grain in each table comment.

**Q56 🔴 Design a warehouse for an e-commerce company in 30 minutes. How do you start?** *(15, 16)*
Ask clarifying questions first (key questions, sources, volumes, freshness, history needs). List processes (orders, payments, shipments, returns, inventory) in a bus matrix. Pick one process, declare its grain (an order line), list conformed dimensions (date, customer SCD2, product, store/channel) and measures, then cover the patterns (accumulating snapshot for fulfilment, returns as a separate fact), the physical design (clustering on date, incremental MERGE) and tests. Finish with a sample query that answers a business question.

**Q57 🔴 Revenue in the dashboard doesn't match finance. How do you investigate?** *(14, 15)*
Reconcile step by step: the source totals versus Bronze versus Silver versus the fact, for the same period. Common causes: different definitions (gross vs net, cancelled or returned orders, tax), time zones and cut-off times, duplicates from the load, fan-out joins (SCD2 natural-key join, bridge without weights), late-arriving data, and currency conversion. Fix the root cause, add a reconciliation test, and define the metric once in the semantic layer.

**Q58 🔴 The business wants to change the grain of an existing fact (from daily to hourly). What do you do?** *(04, 05)*
A finer grain needs the atomic source. If Bronze still has it, build a new fact at the hourly grain (a new table, not an in-place change), backfill from the raw data, re-point the reports, and keep the daily fact as an aggregate built from the new one. If the source data is already aggregated to daily, history can't be recovered: start capturing it now and tell the business clearly.

**Q59 🔴 How do you handle a source system migration (new customer ids) without breaking the warehouse?** *(06, 09, 14)*
Surrogate keys protect the facts. Map the new ids to the existing customers in a cross-reference table (or as extra business keys in a Data Vault hub or same-as link), keep the durable master customer key, and continue the SCD2 history. Run the old and new feeds in parallel and reconcile them before switching over. Announce it through the data contract.

**Q60 🔴 What are the trade-offs of Kimball, Data Vault and OBT? When would you use each?** *(04, 09, 10)*
Kimball star: intuitive, BI-friendly, performant, with conformed history; needs upfront design and ETL for SCDs. Data Vault: flexible, auditable and parallel-loadable for many changing sources; many tables, not queryable directly. OBT: the simplest for consumers and fast; poor history handling and duplication. A typical modern stack combines them: raw/Bronze → Silver (possibly a vault) → Gold stars → OBTs or a semantic layer for specific consumers.

---

## Rapid-fire round (answer in one line)

| Question | Answer |
|---|---|
| Most atomic grain for sales? | One row per order line (or per scan at a POS) |
| Can you sum an account balance over days? | No: semi-additive. Use the period-end value or an average |
| What's in a factless fact? | Only foreign keys (events or coverage), and maybe a count of 1 |
| Key for the unknown member? | `-1` (with "Unknown" attributes) |
| What type is order_id in a fact? | A degenerate dimension |
| Type 1 or 2 for a typo fix? | Type 1 |
| What marks the current SCD2 row? | `is_current = true` and/or `valid_to = '9999-12-31'` |
| Data Vault table types? | Hubs, links, satellites (plus PIT and bridge tables) |
| Are Delta PKs enforced? | No: informational; test them |
| CTR across campaigns? | `SUM(clicks) / SUM(impressions)` |
| Star or snowflake by default? | Star |
| dbt's SCD2 feature? | Snapshots |

**Next:** [20-practice-plan-and-checklist.md](20-practice-plan-and-checklist.md)
