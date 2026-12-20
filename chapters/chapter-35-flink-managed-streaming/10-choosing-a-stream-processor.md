# 10: Choosing a Stream Processor (and Flink for AI)

> Interviews and design reviews ask "why Flink?" more often than "how does Flink work?". Here is a decision guide across the engines in this course, plus where Flink is going with AI.

---

## 1. Decision table
| | **Flink** | **Spark Structured Streaming** | **Kafka Streams** | **Beam / Dataflow** | **Streaming DB** (RisingWave, Materialize) |
|---|---|---|---|---|---|
| Model | Event at a time | Micro-batch (real-time mode in 4.1+) | Library inside your app | Unified model on a runner | Incrementally maintained SQL views |
| Latency | ms | ~1 s typical; ms in real-time mode with limits | ms | s (Dataflow) | ms–s |
| State | Very large (RocksDB, ForSt) | Large (RocksDB state store) | Local RocksDB + changelog topics | Runner-managed | Built in |
| Event time, late data | Best in class | Good (watermarks, no allowed-lateness side outputs) | Grace periods | Excellent (triggers, panes) | Varies |
| Ops | Cluster (or managed service) | Spark cluster/Databricks | Just your service, Kafka only | Serverless on GCP | A database to run |
| Best for | Fraud, live ops, CDC pipelines, streaming lakehouse | Teams already on Spark; streaming ETL into Delta | Microservice-level stream logic | GCP-first teams | Serving fresh SQL results to apps |

**Spark real-time mode** (Spark 4.1+) removes the micro-batch floor for Kafka-to-Kafka pipelines (milliseconds), with limits: Kafka source, update output mode, no stream-stream joins or session windows, and the Kafka sink is at-least-once. Good news for Spark shops; Flink still leads for rich stateful event-time logic.

## 2. Questions that decide it
1. **What latency does the business need?** Seconds → micro-batch is fine and cheaper. Milliseconds for decisions (fraud, dispatch) → Flink or Kafka Streams.
2. **How big and long-lived is the state?** Hours of per-key state for millions of keys → Flink.
3. **Who will run it?** No platform team → managed Flink, Confluent Flink SQL, or Dataflow.
4. **What does the team know?** A Spark team shipping in Spark beats a Flink project that never stabilises.
5. **Where do results go?** Lakehouse tables (Flink/Spark), apps querying fresh aggregates (streaming DB or Flink + a serving store), other services (Kafka Streams).

## 3. FoodRun's choices
| Use case | Choice | Why |
|---|---|---|
| Live city dashboard (5-min revenue) | Flink SQL window → Kafka → dashboard | Lesson 03, mini project |
| Order SLA alerts | Flink SQL interval LEFT JOIN, or a KeyedProcessFunction for custom rules | Lessons 04, 06 |
| Orders table in the lake within minutes | Flink CDC → Paimon/Iceberg | Lesson 07 |
| Hourly finance revenue | Batch (dbt/Spark) on the lake | Exactness over latency |
| Rider ETA model features | Flink keyed state → online feature store | Large per-rider state, ms latency |
| Recommendation clicks for a microservice | Kafka Streams in the service | No separate cluster |

## 4. Flink and AI (2.1–2.2)
- **`ML_PREDICT`** in SQL calls a registered model (e.g. an OpenAI-compatible endpoint) per row, optionally async: classify support messages or tag menu items as they stream.
- **`VECTOR_SEARCH`** in SQL looks up nearest neighbours in a vector store: real-time retrieval for RAG.
- **PyFlink async functions** call an LLM or HTTP service without blocking the stream, with concurrency limits and retries.
- Typical pattern: Flink keeps embeddings and features fresh (CDC → embed → vector store) so AI applications answer from current data. Ch 36 builds on this.

Cost and latency of LLM calls dominate; batch rows, cache results, and keep a non-AI fallback for when the model endpoint is slow.

## Check yourself
1. Give two cases where you would *not* choose Flink.
2. What did Spark real-time mode change, and what can't it do yet?
3. Sketch a pipeline that keeps a restaurant-search vector index fresh as menus change in Postgres.

---

**Next:** [11: Mini Project: FoodRun Live Operations](11-mini-project-foodrun-live-ops.md)
