# 13: BigQuery ML, Gemini and Newer GCP Data Features (2025–2026)

> Google now sells its data stack as an "agentic data cloud": AI functions in SQL, agents that write pipelines, and open lakehouse tables. As a data engineer you need to know what these are, when they help, and what they cost. Names change fast: check the [BigQuery release notes](https://cloud.google.com/bigquery/docs/release-notes) before an interview.

---

## 1. Machine learning and AI from SQL
| Feature | What it is | Data engineering use |
|---|---|---|
| **BigQuery ML** | `CREATE MODEL` (linear/logistic regression, boosted trees, k-means, ARIMA_PLUS, matrix factorisation, imported TensorFlow/ONNX) | Churn or ETA models next to the data; forecasts with `ML.FORECAST` |
| **AI functions** (`AI.GENERATE`, `AI.GENERATE_TABLE`, `AI.CLASSIFY`, `AI.IF`, `AI.SCORE`, `ML.GENERATE_TEXT`) | Call Gemini (or other models) row by row from SQL | Classify support tickets, extract fields from reviews, summarise |
| `ML.GENERATE_EMBEDDING` + `VECTOR_SEARCH` + vector indexes | Embeddings and similarity search in BigQuery | Dedupe restaurant names, semantic search over menus |
| `AI.FORECAST` (TimesFM) | Pretrained time-series forecasting, no training | Order volume forecasts per city |
| Object tables | Tables over images/PDFs in GCS | Extract invoice fields with AI functions |
| Vertex AI (the model platform, now part of Google's agent platform) | Training, serving, pipelines, feature store | Real-time features from BigQuery/Bigtable |
Costs: AI functions are billed per model call/token on top of query cost, and are slow per row. Filter first, batch, store results (don't regenerate every run), and test quality on a labelled sample (Ch 21, Ch 36).
```sql
-- classify one week of support tickets once, keep the result
CREATE OR REPLACE TABLE core.ticket_labels AS
SELECT ticket_id,
       AI.CLASSIFY(text, ['late delivery', 'wrong item', 'refund', 'app bug', 'other']) AS label
FROM raw.support_tickets
WHERE created_date BETWEEN '2026-12-01' AND '2026-12-07';
```
(The exact signatures of AI functions are still changing; check the current docs.)

## 2. Agents and assistants for data work
| Feature | One line |
|---|---|
| Gemini in BigQuery | SQL and Python completion, explanations, data canvas |
| Data Engineering Agent (GA 2026) | Builds and edits pipelines (Dataform, Spark, Airflow) from a description |
| Data Science Agent | Notebooks: exploration, models, charts |
| Conversational Analytics | Natural-language questions over BigQuery and Looker, grounded in the semantic layer |
| MCP servers for BigQuery, Pub/Sub, Bigtable, Kafka, databases | Let AI agents (including coding assistants) use these services through managed endpoints |
They speed up the typing, not the thinking: you still own the grain, the tests, the cost and the review (Ch 36).

## 3. Lakehouse and streaming additions
| Feature | One line |
|---|---|
| BigQuery tables for Apache Iceberg (BigLake) | Iceberg in your GCS bucket, written by BigQuery and readable by Spark/Flink/Trino through the Iceberg REST catalog |
| Cross-cloud lakehouse and federation (preview) | Query tables governed by other catalogs (Unity, Glue, Polaris) |
| **Continuous queries** | SQL that runs forever over new rows; stateful joins and windows in preview (2026); write to Pub/Sub, Bigtable, Spanner or tables |
| Pub/Sub single message transforms, AI inference SMT | Reshape or enrich messages in flight |
| Managed Service for Apache Kafka + managed Connect | Kafka without running brokers |
| Fluid scaling for editions | Autoscaling that follows load more closely, lowering cost |

## 4. What to say in an interview
"I'd use BigQuery ML or AI functions for batch enrichment where the data already lives, with results stored and costs capped; Vertex AI when I need custom models or low-latency serving; continuous queries or Dataflow for real-time; and Iceberg tables if Spark and BigQuery must share data without copies."

## Check yourself
1. Why store the output of an AI classification instead of calling the function in every dashboard query?
2. When would continuous queries replace a Dataflow job, and when not?
3. What does an Iceberg table give you that a native BigQuery table doesn't?

---

**Next:** [14: Mini Project: FoodRun Order Events on GCP](14-mini-project-foodrun-on-gcp.md)
