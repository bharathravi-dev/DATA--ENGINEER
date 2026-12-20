# Chapter 36: AI-Era Data Engineering

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md) (AI and data). Added after the [course gap report](../../COURSE_GAP_REPORT.md).
> Previous: [Chapter 35: Apache Flink & Managed Streaming](../chapter-35-flink-managed-streaming/README.md) · Next: [Chapter 37: Real-Cloud Labs](../chapter-37-real-cloud-labs/README.md)
>
> **Before you start:** Start after Ch 21 (and Ch 20 for quality checks). Needs Python 3.10 or newer; no API key.

## Why this chapter matters
- Ch 21 taught RAG, embeddings and vector stores. Since then the job changed again: data engineers now **run LLM calls inside pipelines** (classify, extract, summarise millions of rows), **expose data to AI agents** (MCP servers, semantic layers, text-to-SQL) and **govern model traffic** (gateways, budgets, PII, audit).
- Interviews for senior and architect roles now ask: "How would you label 10 million support tickets with an LLM, and what would it cost?", "How do you know the labels are right?", "How do you let an agent query the warehouse safely?".
- The skills are mostly ones you already have: idempotency, incremental loads, data quality, cost control and access control, applied to a new kind of expensive, non-deterministic function.

## How this chapter is organised
Lesson 01 maps the field. 02–04 are about **AI inside pipelines**: batch LLM calls, evaluation, and AI functions in SQL. 05–07 are about **data for AI**: text-to-SQL, semantic layers, MCP servers and AI gateways. 08–09 cover using AI coding assistants safely and making a platform agent-ready. The mini project ties it together for FoodRun's customer reviews.

| File | What you'll learn | Time |
|---|---|---|
| [01-ai-era-data-engineering-map.md](01-ai-era-data-engineering-map.md) ⭐ | The three jobs: AI in pipelines, data for AI, governing AI; what changed since Ch 21 | 30 min |
| [02-llm-calls-inside-pipelines.md](02-llm-calls-inside-pipelines.md) ⭐⭐⭐ | Cache, concurrency, retries, JSON repair, schema validation, DLQ, tokens and cost | 1.5 hrs |
| [03-evaluating-llm-outputs.md](03-evaluating-llm-outputs.md) ⭐⭐⭐ | Gold sets, baselines, per-class metrics, eval gates, confidence routing, LLM judges | 1.5 hrs |
| [04-ai-sql-functions-in-warehouses.md](04-ai-sql-functions-in-warehouses.md) ⭐⭐ | Databricks AI Functions, Snowflake Cortex AI, BigQuery AI functions; the per-row cost trap | 1 hr |
| [05-text-to-sql-and-semantic-layers.md](05-text-to-sql-and-semantic-layers.md) ⭐⭐⭐ | SQL guardrails with sqlglot, execution accuracy, why semantic layers beat raw SQL | 1.5 hrs |
| [06-mcp-servers-over-data.md](06-mcp-servers-over-data.md) ⭐⭐⭐ | A real MCP server over the FoodRun warehouse: tools, resources, prompts, audit | 1.5 hrs |
| [07-ai-gateways-and-governance.md](07-ai-gateways-and-governance.md) ⭐⭐ | Budgets, rate limits, PII redaction, prompt injection, fallback, audit logs | 1 hr |
| [08-ai-coding-assistants-safely.md](08-ai-coding-assistants-safely.md) ⭐⭐ | Reviewing AI-written SQL and PySpark; a static checker; team rules | 45 min |
| [09-agent-ready-data-platforms.md](09-agent-ready-data-platforms.md) ⭐⭐ | Metadata, contracts, permissions and observability that agents need | 45 min |
| [10-mini-project-foodrun-review-insights.md](10-mini-project-foodrun-review-insights.md) ⭐⭐⭐ | **Mini project:** incremental LLM pipeline with eval gate, MCP tool and cost report | 3 hrs |
| [11-exercises.md](11-exercises.md) | 12 exercises | |
| [12-solutions.md](12-solutions.md) | Solutions (6 checked by code) | |
| [13-interview-questions.md](13-interview-questions.md) | 35 questions + rapid fire | |
| [14-practice-plan-and-checklist.md](14-practice-plan-and-checklist.md) | 2-week plan and checklist | |

## How to use this chapter
1. `cd project && ./run_local.sh` creates a virtualenv (Python 3.10+), installs `requirements.txt`, runs 7 labs, the mini project, the solutions and 15 tests in about a minute. Outputs go to `results/`.
2. **No API key is needed.** The labs use `MockLLM` in [project/common.py](project/common.py), a deterministic stand-in that behaves like a model API under load: it is sometimes wrong, sometimes returns broken JSON, sometimes answers 429 and takes a few milliseconds per call. The pipeline code is the same code you would point at a real model.
3. Optional: [project/real/](project/real/README.md) has the same steps against the Claude API, the Message Batches API, and Databricks, Snowflake and BigQuery AI functions (**not run here**).

**What runs locally:** the MCP server is real (official `mcp` Python SDK 2.3, protocol 2026-07-28, tested in-process and over stdio). DuckDB, sqlglot, pydantic and scikit-learn are real. **Simulated:** model answers, their accuracy and their token counts (about 4 characters per token). Prices are Anthropic's published per-token prices, cached 2026-11-03. Accuracy numbers in this chapter describe the simulation, not any real model.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 21: RAG, embeddings, vector databases, MLOps | Ch 37: real-cloud labs (run `real/` on an account) |
| Ch 20: data quality and governance | Ch 38: extra skills |
| Ch 26: idempotency, DLQs, security, FinOps | |
| Ch 30: semantic layers for BI; Ch 32: Snowflake; Ch 34: Fabric | |

## Key references
| Resource | Why |
|---|---|
| [Anthropic API docs: structured outputs, batches, pricing](https://docs.claude.com/) | Lessons 02, 03 |
| [Databricks AI Functions](https://docs.databricks.com/aws/large-language-models/ai-functions) | Lesson 04 |
| [Snowflake Cortex AI Functions](https://docs.snowflake.com/en/user-guide/snowflake-cortex/aisql) | Lesson 04 |
| [BigQuery generative AI overview](https://docs.cloud.google.com/bigquery/docs/generative-ai-overview) | Lesson 04 |
| [MCP 2026-07-28 release notes](https://blog.modelcontextprotocol.io/posts/2026-07-28/) | Lesson 06 |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | Lesson 06 |
| [sqlglot](https://github.com/tobymao/sqlglot) | Lessons 05, 08 |
