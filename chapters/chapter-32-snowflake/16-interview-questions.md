# 16: Interview Questions

> Snowflake questions asked of data engineers, analytics engineers and architects. 🟢 basic · 🟡 intermediate · 🔴 advanced. The lesson number is in brackets.

## A. Architecture and loading (Q1–Q8)

**Q1 🟢 Describe Snowflake's architecture.** *(01)*
Three layers: **storage** (compressed columnar micro-partitions in cloud object storage), **compute** (virtual warehouses, independent clusters you size and start/stop) and **cloud services** (metadata, optimizer, security, transactions). Storage and compute scale separately, so many warehouses can read the same data without competing.

**Q2 🟢 What is a micro-partition?** *(01, 06)*
An immutable file of about 50–500 MB uncompressed, stored by column, with min/max and other metadata per column. Snowflake creates them automatically in load order. The optimizer uses the metadata to skip partitions (pruning). Updates write new micro-partitions; old ones are kept for time travel.

**Q3 🟢 Internal vs external stages?** *(02)*
Internal stages (user `@~`, table `@%t`, named `@s`) store files inside Snowflake; you upload with `PUT`. External stages point to your S3/GCS/Azure bucket through a storage integration (an IAM role, no keys in SQL). Most production loads use external stages because files already land in the lake.

**Q4 🟡 Why is rerunning `COPY INTO` safe?** *(02)*
Snowflake keeps load metadata per table for 64 days and skips files it already loaded. Our lab: the second COPY processed 0 files. Traps: `FORCE = TRUE` reloads everything; a file rewritten in place with new content gets a new checksum and loads again; files older than 64 days with unknown load status need `LOAD_UNCERTAIN_FILES`.

**Q5 🟡 COPY vs Snowpipe vs Snowpipe Streaming vs Openflow?** *(02, 11)*
COPY: batch, on your warehouse, you schedule it. Snowpipe: serverless, file-based, triggered by bucket events, latency about a minute. Snowpipe Streaming: rows through the SDK or Kafka connector, no files, seconds of latency. Openflow: managed connectors (CDC, SaaS, files) built on NiFi. Choose by latency need and where the data starts.

**Q6 🟡 How do you handle bad records during a load?** *(02)*
`ON_ERROR = CONTINUE` (or `SKIP_FILE`) to keep going, then `VALIDATE(table, job_id => ...)` or `VALIDATION_MODE = RETURN_ERRORS` to see the rejected rows. Better: land raw into a VARIANT column so nothing fails at load, and split good/bad in the transform with a quarantine table (same pattern as Ch 31).

**Q7 🟡 What file sizes should you aim for?** *(02)*
Roughly 100–250 MB compressed per file. Thousands of tiny files mean overhead per file (and Snowpipe charges per file); one giant file can't be loaded in parallel. Fix it upstream (batch writes) or compact before loading.

**Q8 🟢 How do you load JSON?** *(03)*
Into a `VARIANT` column with `FILE_FORMAT = (TYPE = JSON)`, often with `STRIP_OUTER_ARRAY = TRUE`. Then query with paths (`raw:customer.city::string`) and `LATERAL FLATTEN` for arrays. Keep the raw VARIANT and build typed tables on top, so schema changes don't break the load.

## B. SQL and transformation (Q9–Q15)

**Q9 🟢 What does QUALIFY do?** *(04)*
It filters on a window function, like HAVING does for GROUP BY. `QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_ts DESC) = 1` keeps the latest event per order without a subquery.

**Q10 🟡 How does FLATTEN work and what's the trap?** *(03)*
`LATERAL FLATTEN(input => raw:items)` returns one row per element with `value`, `index`, `key`, `path`. Trap: rows with an empty or missing array disappear unless you use `OUTER => TRUE`. Totals after flattening must be checked against the source (our lab: gross ₹865,803.46 matched Python).

**Q11 🟡 Write an idempotent upsert.** *(04)*
`MERGE INTO core.orders t USING (latest row per key, deduped with QUALIFY) s ON t.order_id = s.order_id WHEN MATCHED AND s.event_ts > t.updated_at THEN UPDATE ... WHEN NOT MATCHED THEN INSERT ...`. Dedupe the source first (MERGE fails or is nondeterministic with duplicate keys), and guard updates with a timestamp or version so late or replayed data can't overwrite newer data. Lab: first run (726 inserted, 0 updated), rerun (0, 0).

**Q12 🔴 Implement SCD type 2 in Snowflake.** *(04)*
Two statements in one transaction: (1) `UPDATE` current rows whose tracked attributes changed, setting `valid_to` and `is_current = FALSE`; (2) `INSERT` new versions for changed and new keys. Or one MERGE with a staged union (the "null merge key" trick). Compare with a hash of tracked columns. Test: exactly one current row per key (lab: 304 rows, 301 current).

**Q13 🟡 Streams: what are they and when is a stream consumed?** *(05)*
A stream is an offset on a table that returns changed rows with `METADATA$ACTION`, `METADATA$ISUPDATE`, `METADATA$ROW_ID`. The offset moves only when the stream is read in a DML statement that commits. A `SELECT` doesn't consume it. If it isn't consumed within the table's retention (extended up to 14 days by default) it goes stale and must be recreated.

**Q14 🟡 Tasks vs dynamic tables vs dbt?** *(05)*
Tasks: scheduled or triggered SQL/procedures, chained in a graph, often `WHEN SYSTEM$STREAM_HAS_DATA('s')`. Dynamic tables: declare the result query and a `TARGET_LAG`, Snowflake refreshes incrementally when it can. dbt: version-controlled models, tests, docs and CI, run by an orchestrator (or as dbt Projects on Snowflake). Common combo: dbt for modelling and tests, dynamic tables for a few near-real-time layers, tasks for glue.

**Q15 🔴 A dynamic table keeps doing full refreshes. Why?** *(05)*
Its query uses something incremental refresh doesn't support (certain functions, non-deterministic expressions, some join or window shapes), or `REFRESH_MODE = AUTO` chose full refresh. Check `SHOW DYNAMIC TABLES` / `DYNAMIC_TABLE_REFRESH_HISTORY` for the refresh mode and reason, simplify the query or split it into stages, and set `REFRESH_MODE = INCREMENTAL` so it fails loudly instead of silently costing more.

## C. Performance and cost (Q16–Q24)

**Q16 🟢 What is pruning and how do you check it?** *(06)*
Skipping micro-partitions whose min/max can't match the filter. In the Query Profile compare "partitions scanned" with "partitions total". Lab: a one-week date filter scanned 4 of 200 partitions on a table clustered by date, 26 in arrival order and all 200 in random order.

**Q17 🟡 When should you add a clustering key?** *(06)*
Large tables (multi-TB), queried mostly by a filter column that doesn't follow load order, with poor pruning shown in the profile. Not for small tables or tables that change constantly (automatic clustering costs credits). Check `SYSTEM$CLUSTERING_INFORMATION` depth before and after (lab: depth 200 random, 42.47 arrival order, 2.99 clustered).

**Q18 🟡 Name Snowflake's caches.** *(06)*
Result cache (cloud services, 24 h, reused if the query text and data are unchanged; free), warehouse local disk cache (lost when the warehouse suspends), and metadata (count/min/max answered without a warehouse). Benchmarks must disable the result cache (`USE_CACHED_RESULT = FALSE`).

**Q19 🟡 Scale up or scale out?** *(06, 07)*
Up (bigger size) for one slow, heavy query: more memory and CPU, less spilling. Out (multi-cluster warehouse, Enterprise) for many concurrent queries queuing. Signs: spilling to local/remote storage → up; queued time → out.

**Q20 🟡 How is Snowflake compute billed?** *(07)*
Credits per second while a warehouse runs, 60-second minimum each time it resumes. Each size up doubles credits per hour (XS 1, S 2, M 4, L 8, XL 16). Serverless features (Snowpipe, automatic clustering, search optimization, tasks without a warehouse) bill their own credits. Cloud services is billed only above 10% of daily warehouse use.

**Q21 🔴 A BI warehouse costs too much. What do you do?** *(07)*
Look at `WAREHOUSE_METERING_HISTORY` and `QUERY_HISTORY`: idle time, query count, size. Levers: auto-suspend (lab: 600 s → 60 s saved 22%), right size (BI queries often fine on XS/S), result cache and pre-aggregated tables, multi-cluster with economy policy for peaks, resource monitors with notify/suspend, separate warehouses per team for chargeback. In our 1,000-queries simulation XS cost 10.01 credits vs M 40.03: bigger isn't cheaper when queries are short.

**Q22 🔴 Why can a bigger warehouse be cheaper?** *(07)*
If the job scales well, double size halves the time, so credits stay the same and you finish sooner. If it was spilling, the bigger size removes the spill and can finish more than twice as fast, costing less. Lab nightly job: XS 2.02 credits, M 2.07, XL 2.27; nearly flat, so pick by deadline.

**Q23 🟡 What drives storage cost besides your data?** *(07, 09)*
Time-travel and fail-safe bytes. Tables rewritten often (full refresh daily) keep old micro-partitions for the whole retention window plus 7 days fail-safe. Use transient tables for staging and rebuildable data, and shorter retention on huge churny tables.

**Q24 🔴 Search optimization vs clustering vs materialized views vs query acceleration?** *(06)*
Search optimization: point lookups and selective filters on high-cardinality columns (an id, a substring). Clustering: range filters on a big table. Materialized views: a repeated aggregate on one table, maintained automatically. Query acceleration: offloads parts of large scans for outlier queries. All cost credits in the background; measure before and after.

## D. Security, governance and data sharing (Q25–Q30)

**Q25 🟢 How does Snowflake access control work?** *(08)*
Privileges are granted to roles, roles to users and to other roles (a hierarchy: a parent inherits its children's privileges). Plus discretionary ownership. System roles: ACCOUNTADMIN, SECURITYADMIN, USERADMIN, SYSADMIN, PUBLIC. Custom roles roll up to SYSADMIN.

**Q26 🟡 Design roles for a data platform.** *(08)*
Access roles per schema and privilege level (e.g. `RAW_WRITE`, `MARTS_READ`), granted to functional roles (`LOADER`, `DATA_ENGINEER`, `ANALYST`, `FINANCE`), granted to users or groups via SCIM. Future grants on schemas. Service users with key-pair or OAuth, no passwords. ACCOUNTADMIN for a few people with MFA, never for daily work.

**Q27 🟡 Row access policy vs masking policy?** *(08)*
A row access policy filters rows per role or user (meera sees only Chennai and Bengaluru, often through a mapping table). A masking policy changes column values per role (`98******10`). Both are Enterprise features, attached to tables or by tag. Test them by running the same query as each role, as lab 08 does.

**Q28 🟡 What is zero-copy cloning good for?** *(09)*
Instant copies of a table, schema or database that share micro-partitions until something changes: dev/test from prod data, write-audit-publish (`CLONE`, build, test, `ALTER TABLE ... SWAP WITH`), and safe experiments. You pay only for changed data. Grants and some objects (like pipes on external stages) need care.

**Q29 🟡 Explain time travel and fail-safe.** *(09)*
Time travel: query or restore data as of a time, offset or statement (`AT`/`BEFORE`), `UNDROP`. Up to 1 day on Standard, up to 90 days on Enterprise for permanent tables. Fail-safe: 7 more days for permanent tables, recoverable only by Snowflake Support, not a backup strategy you control.

**Q30 🔴 How does secure data sharing work, and how do you share across regions?** *(09)*
A share grants another account read access to your objects with no copy and no ETL; the consumer pays for their compute. For non-Snowflake customers, reader accounts (you pay). Across regions or clouds you replicate first (database replication or listings with auto-fulfilment). Share secure views to control exactly what's exposed.

## E. Snowpark, AI and platform choice (Q31–Q35)

**Q31 🟡 Snowpark vs PySpark?** *(10)*
Similar DataFrame API, but Snowpark builds SQL that runs inside Snowflake's engine; no cluster to manage and data doesn't leave. PySpark runs on a Spark cluster and suits heavy custom code, ML at scale and multi-source lakehouse work. Python UDFs/UDTFs and stored procedures in Snowpark run in a sandboxed Python with approved packages.

**Q32 🟡 Where do you see the Snowpark "lazy" behaviour?** *(10)*
Transformations only build a query; `collect()`, `show()`, `to_pandas()` or a write run it. Call `.queries` or `explain()` to see the SQL. Avoid `to_pandas()` on big data: it pulls everything to the client.

**Q33 🟡 What would you use Cortex AI functions for in a pipeline?** *(11)*
Classifying support tickets, extracting fields from documents into columns, sentiment on reviews, embeddings for search. Filter rows first, batch, store results (don't recompute), watch per-token cost, and test quality on a labelled sample.

**Q34 🔴 Why would you store data as Iceberg tables in Snowflake?** *(11)*
One copy in your own bucket that Spark, Flink, Trino and Snowflake can all read, avoiding lock-in and duplicate pipelines. Snowflake-managed Iceberg lets Snowflake write and others read via the catalog; externally managed (Glue, Open Catalog, Unity) lets other engines write. Trade-offs: some features differ from native tables, and you manage the bucket.

**Q35 🔴 Snowflake, Databricks or BigQuery for a new platform?** *(12)*
Start from the workload and team, not the brand. SQL-heavy analytics and BI with a small team and many consumers: Snowflake or BigQuery (BigQuery if already on GCP and serverless pricing fits). Heavy Spark, streaming, ML and lakehouse on open formats: Databricks. Then check cost model (warehouses vs DBUs vs slots/bytes), governance needs, existing cloud, and skills. Say the trade-off you're accepting.

## Rapid fire
| Question | Short answer |
|---|---|
| Max time-travel retention? | 90 days (Enterprise, permanent tables) |
| Fail-safe length? | 7 days, Support-only |
| Load metadata kept for? | 64 days |
| Resume minimum billing? | 60 seconds |
| Result cache lifetime? | 24 hours since last use |
| Consumes a stream? | DML that reads it and commits |
| Table type with no fail-safe? | Transient and temporary |
| Credits per hour for M? | 4 |

---

**Next:** [17: Practice Plan and Checklist](17-practice-plan-and-checklist.md)
