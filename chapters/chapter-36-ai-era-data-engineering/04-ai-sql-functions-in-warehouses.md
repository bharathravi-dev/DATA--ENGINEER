# 04: AI Functions in Warehouse SQL

> Every major warehouse now lets you call a model from SQL: `ai_classify` in Databricks, `AI_CLASSIFY` in Snowflake, `AI.CLASSIFY` in BigQuery. They are the easiest way to put AI in a pipeline, and the easiest way to run up a bill, because each row is a paid model call.

**Code:** [project/labs/lab_04_ai_sql_functions.py](project/labs/lab_04_ai_sql_functions.py) · **Output:** [results/lab_04_ai_sql_functions.txt](project/results/lab_04_ai_sql_functions.txt) · **Warehouse SQL (NOT RUN):** [project/real/ai_sql_functions.sql](project/real/ai_sql_functions.sql)

---

## 1. The functions (December 2026)
| Task | Databricks | Snowflake Cortex | BigQuery |
|---|---|---|---|
| Classify into your labels | `ai_classify` | `AI_CLASSIFY` | `AI.CLASSIFY` |
| Yes/no filter | `ai_decide` | `AI_FILTER` | `AI.IF` |
| Your own prompt | `ai_query` (any serving endpoint), `ai_gen` | `AI_COMPLETE` | `AI.GENERATE`, `AI.GENERATE_TABLE` |
| Extract fields | `ai_extract` | `AI_EXTRACT` | `AI.GENERATE` with an output schema |
| Summarise across rows | `ai_summarize` (per row) | `AI_AGG`, `AI_SUMMARIZE_AGG` | `AI.AGG` |
| Rank / score | | | `AI.SCORE` |
| Sentiment, translate, mask PII | `ai_analyze_sentiment`, `ai_translate`, `ai_mask` | `AI_SENTIMENT`, `AI_TRANSLATE`, `AI_REDACT` | via `AI.GENERATE` |
| Parse documents | `ai_parse_document` | `AI_PARSE_DOCUMENT` | `ML.PROCESS_DOCUMENT` / `AI.GENERATE` on PDFs |
| Embeddings | `ai_embed` | `AI_EMBED` | `ML.GENERATE_EMBEDDING` |
| Count tokens first | | `AI_COUNT_TOKENS` | `AI.COUNT_TOKENS` |

Names and preview/GA status change every few months; check the docs linked in the README before you use one. Billing differs too: Databricks bills task functions on serverless GPU on top of SQL compute (visible in `system.billing.usage`), Snowflake bills Cortex usage in credits per token, BigQuery bills the Vertex AI calls plus query compute.

## 2. The lab: one UDF, seven queries
The lab registers `ai_classify(text, labels)` as a DuckDB UDF that calls `MockLLM` once per row, then counts calls:
```
Dry run before spending: 2000 rows, ~279,034 input tokens -> ~$2.32 at claude-opus-5-5 prices

== Without a cache ==
query                                 rows  ai_calls  usd
A naive: every row                    2000  2000      2.3104
B function in SELECT and WHERE        6     3633      4.2074
C filter first (rating<=2, last day)  254   254       0.2972
D dedupe texts first                  2000  1209      1.4163

== With cache + materialised table ==
E materialise day 1-6 (cached UDF)    1607  1025      1.1988
F incremental: add day 7              285   135       0.1597
G dashboards read the table           7     0         0.0000
```

## 3. What each query teaches
- **A:** one call per row. A table of 100M rows is 100M calls.
- **B:** the function appears in `SELECT` and `WHERE`, so most rows are classified **twice** (3,633 calls for 2,000 rows). Engines do not reliably reuse results of non-deterministic functions. Compute once in a CTE or table, then filter.
- **C:** filter on cheap columns first (rating, date, language). 254 calls instead of 2,000.
- **D:** classify `DISTINCT text`, then join back. 1,209 calls.
- **E–F:** materialise results into a table keyed by `review_id` and only classify rows not yet in it. Day 7 costs 135 calls.
- **G:** dashboards and analysts read the table. **Never put an AI function inside a view that a dashboard queries;** every refresh would pay again.

## 4. Patterns for production
```sql
-- Databricks: incremental, filtered, materialised (see real/ai_sql_functions.sql)
MERGE INTO gold.review_ai t
USING (SELECT review_id, ai_classify(text, ARRAY('late_delivery', ...)) AS category
       FROM silver.reviews
       WHERE review_date = current_date() - 1
         AND review_id NOT IN (SELECT review_id FROM gold.review_ai)) s
ON t.review_id = s.review_id
WHEN NOT MATCHED THEN INSERT *;
```
- Estimate first (`AI_COUNT_TOKENS`, `AI.COUNT_TOKENS`, or `count(*) × average tokens`).
- Run on a 1% sample and evaluate against the gold set (lesson 03) before the full table.
- Use the platform's batch mode for big jobs (Databricks: one `ai_query` over the full dataset rather than many small batches, or an AI Function job task that only processes new inputs).
- Tag queries or use a separate warehouse/compute for AI work so cost shows up per pipeline.
- Record the model/endpoint name in the output table; when the provider updates a model, results change.

## 5. AI functions vs your own pipeline (lesson 02)
| | Warehouse AI functions | Own pipeline (Python + API) |
|---|---|---|
| Setup | One SQL line | Code, retries, cache, deployment |
| Governance | Inside the warehouse's access control and audit | You build it (or use a gateway, lesson 07) |
| Models | The platform's menu | Any model, any provider |
| Control | Limited retries, prompts, validation | Full: repair, DLQ, eval gates, caching |
| Cost visibility | Platform billing tables | Your token logs |
| Best for | Analysts, moderate volumes, data already in the warehouse | High volume, strict quality, custom logic |

Many teams use both: AI functions for exploration and small jobs, a governed pipeline for the high-volume production labels.

## Check yourself
1. Query B made 3,633 calls for 2,000 rows. Rewrite it so it makes at most 2,000.
2. Why is an AI function inside a view a cost bug?
3. Name the Snowflake and BigQuery equivalents of Databricks `ai_classify`.

---

**Next:** [05: Text-to-SQL and Semantic Layers](05-text-to-sql-and-semantic-layers.md)
