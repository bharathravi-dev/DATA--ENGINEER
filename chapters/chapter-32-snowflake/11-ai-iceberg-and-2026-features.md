# 11: AI, Iceberg and Newer Features (2025–2026)

> Snowflake has moved from "warehouse" to "data and AI platform". As a data engineer you need to know what these features are, when they help, and what they cost. Feature names change often: check the [release notes](https://docs.snowflake.com/en/release-notes/new-features-2026) before an interview.

**Real SQL:** [project/snowflake_sql/11_cortex_iceberg.sql](project/snowflake_sql/11_cortex_iceberg.sql) (not run here)

---

## 1. Cortex AI in SQL
| Function | Does |
|---|---|
| `AI_COMPLETE(model, prompt)` | LLM completion inside a query |
| `AI_CLASSIFY(text, labels)` | Pick labels for text (or images) |
| `AI_FILTER(prompt)` | TRUE/FALSE per row from a natural-language condition |
| `AI_AGG(text, instruction)` / `AI_SUMMARIZE_AGG` | Summarise many rows into one answer |
| `AI_SENTIMENT`, `AI_EXTRACT`, `AI_TRANSLATE`, `AI_EMBED`, `AI_PARSE_DOCUMENT` | Common NLP and document tasks |
| Cortex Search | Managed hybrid (vector + keyword) search service for RAG |
| Cortex Analyst + **semantic views** | Natural-language questions answered as SQL over governed metric definitions |
| Snowflake Intelligence / agents | Chat-style agents over your data and documents |
Data engineering uses: classify support tickets in the pipeline, extract fields from PDFs/invoices into tables, embeddings for search. Watch cost (billed per token), latency (slow per row: batch it, filter first), and quality (test with labelled samples, Ch 36).

## 2. Apache Iceberg tables
| Type | Catalog | Who writes |
|---|---|---|
| Snowflake-managed Iceberg | Snowflake (exposed via Horizon Iceberg REST catalog) | Snowflake; others read |
| Externally managed | AWS Glue, Polaris/Open Catalog, Unity, REST catalog | Spark/Flink write; Snowflake reads |
Why: one copy of data in your bucket, readable by Spark, Trino, Flink and Snowflake. Trade-offs: some features differ from native tables; you manage the bucket and its costs.

## 3. Other features worth naming
| Feature | One line |
|---|---|
| Openflow | Managed ingestion (CDC from databases, SaaS, files, streams), based on Apache NiFi |
| Dynamic tables | Declarative incremental pipelines (lesson 05) |
| Gen2 standard warehouses / adaptive compute | Faster hardware; compute that sizes itself (check status in your region) |
| Hybrid tables (Unistore) | Row store for operational point lookups next to analytics |
| Snowflake Postgres | Managed Postgres inside Snowflake for apps (announced 2025) |
| Native Apps / Marketplace | Ship apps and data products to other accounts |
| dbt Projects on Snowflake | Run dbt inside Snowflake with tasks |

## Check yourself
1. Name two pipeline steps you'd do with Cortex functions and one you wouldn't.
2. Why might a company store tables as Iceberg instead of native Snowflake tables?
3. What do semantic views add for natural-language questions?

---

**Next:** [12: Snowflake vs Databricks vs BigQuery (and Redshift, Fabric)](12-snowflake-vs-databricks-vs-bigquery.md)
