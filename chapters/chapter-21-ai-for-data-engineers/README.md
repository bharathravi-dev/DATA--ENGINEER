# Chapter 21: AI for Data Engineers (LLM, RAG)

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-21-ai-for-data-engineers-llm-rag) (Phase 3, covered in the course; feature stores and MLOps are ➕ extra).
> Previous: [Chapter 20: Data Quality, Governance & Observability](../chapter-20-data-quality-governance-observability/README.md) · Next: [Chapter 22: Data Engineering System Design](../chapter-22-system-design/README.md)
>
> **Before you start:** Finish Ch 20 (and Ch 1 and Ch 9 for SQL and DataFrames). Needs Python and runs offline with no API key; Docker is used for the pgvector part.

## Why this chapter matters
- **RAG is a data pipeline.** Parsing, cleaning, PII, versions, access control, incremental loads, quality gates: the hard parts of "chat with our documents" are data engineering, and teams are hiring for them.
- **AI assistants are now part of the job.** Knowing how to give them context and validate what they write is a productivity skill and a safety skill.
- **ML needs good data more than clever models.** Leaky features and training/serving skew are data bugs that data engineers prevent.

## How this chapter is organised
Everything runs locally and offline. FoodRun's policy documents are rendered as real PDFs, parsed, cleaned and chunked; retrieval runs on FAISS and on Postgres + pgvector (Docker); quality is measured on a golden question set. There's no network access to model providers in the lab environment, so **embeddings are local** (TF-IDF, LSA, hashing) and **generation is an extractive stand-in** that returns the best cited sentence. Each lesson says where a real neural embedding model or LLM would change the numbers, and the cloud calls (Bedrock, Azure AI Foundry, Vertex AI) are shown as ⚠️ NOT RUN code. Labs ran on 2026-12-15; outputs in [project/results/](project/results/).

| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-llm-basics-tokens-prompts-embeddings.md](01-llm-basics-tokens-prompts-embeddings.md) ⭐⭐ | Tokens and BPE, context and cost, temperature/top-p, prompt anatomy, embeddings | lab 01 | 1 hr |
| [02-rag-architecture.md](02-rag-architecture.md) ⭐⭐ | Ingestion and query pipelines, failure modes and fixes, RAG vs fine-tuning, agents | lab 05 | 1 hr |
| [03-unstructured-data-prep.md](03-unstructured-data-prep.md) ⭐⭐ | PDF extraction, cleaning, headings, tables, PII, versions, ACLs, JSONL hand-off, Spark at scale | lab 02 | 1 hr |
| [04-chunking-and-retrieval-evaluation.md](04-chunking-and-retrieval-evaluation.md) ⭐⭐ | Chunking strategies, dense/BM25/hybrid, query rewriting, reranking, recall@k, MRR, held-out sets | lab 03 | 1 hr |
| [05-vector-databases.md](05-vector-databases.md) ⭐ | Flat/IVF/HNSW/PQ, pgvector, Pinecone, Databricks Vector Search, choosing, operating | lab 04 | 1 hr |
| [06-cloud-ai-services.md](06-cloud-ai-services.md) ⭐ | Bedrock, Azure AI Foundry, Vertex AI; AI in SQL; batch inference; security and cost | ⚠️ NOT RUN | 45 min |
| [07-ai-assistants-for-sql-and-pyspark.md](07-ai-assistants-for-sql-and-pyspark.md) ⭐⭐ | Schema-aware prompts, a validation harness, the classic assistant bugs | lab 06 | 45 min |
| [08-feature-stores-and-mlops.md](08-feature-stores-and-mlops.md) ➕ | Leakage and point-in-time features, feature stores, MLflow registry and aliases, PSI drift | lab 07 | 1 hr |
| [09-mini-project-support-assistant-pipeline.md](09-mini-project-support-assistant-pipeline.md) ⭐⭐ | **Mini project:** incremental, governed, eval-gated RAG ingestion on pgvector with atomic publish | project | 2 hrs |
| [10-exercises.md](10-exercises.md) | 22 exercises | | |
| [11-solutions.md](11-solutions.md) | Solutions (6 checked by a script) | | |
| [12-interview-questions.md](12-interview-questions.md) | 25 interview questions + rapid-fire | | |
| [13-practice-plan-and-checklist.md](13-practice-plan-and-checklist.md) | 6-day plan and roadmap checklist | | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
2. `./run_labs.sh` runs the 7 labs (about 20 seconds). Lab 04's pgvector part and the mini project start a Postgres container if Docker is running (the mini project falls back to an in-memory store without it).
3. `./run_local.sh` runs the 8 tests, the mini project and the checked solutions.
No cloud account or API key needed.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 1: SQL joins and grain (the fan-out bug in lesson 07) | Ch 22: design a RAG platform or a feature pipeline in system design |
| Ch 4: SCD and as-of joins (point-in-time features) | Ch 23: production scenarios: stale index, cost spikes, bad answers |
| Ch 7, 14: Delta and CDF, streaming (index sync, incremental ingestion) | Ch 25: architecture patterns for AI platforms |
| Ch 18: cloud IAM, private networking, KMS | Ch 26: security, privacy, cost as NFRs for AI systems |
| Ch 20: PII, lineage, monitors, SLOs (same tools, pointed at AI data) | Ch 27: platform engineering: self-service RAG ingestion |

## Key references
| Resource | Why |
|---|---|
| [Amazon Bedrock User Guide](https://docs.aws.amazon.com/bedrock/latest/userguide/what-is-bedrock.html) | Converse API, Knowledge Bases, Guardrails, batch inference |
| [Azure AI Foundry documentation](https://learn.microsoft.com/en-us/azure/ai-foundry/) ⚠️ VERIFY URL | Azure OpenAI, AI Search integration |
| [Vertex AI generative AI docs](https://cloud.google.com/vertex-ai/generative-ai/docs/overview) | Gemini, embeddings, RAG Engine |
| [Databricks Vector Search](https://docs.databricks.com/aws/en/generative-ai/vector-search) ⚠️ VERIFY URL | Delta Sync indexes |
| [pgvector](https://github.com/pgvector/pgvector) | Operators, HNSW/IVFFlat, filtering |
| [FAISS wiki](https://github.com/facebookresearch/faiss/wiki) | Index types and tuning |
| [MLflow documentation](https://mlflow.org/docs/latest/) | Tracking, registry, aliases, GenAI evaluation |
| [Feast](https://docs.feast.dev/) | Open-source feature store concepts |
| [OWASP Top 10 for LLM Applications](https://genai.owasp.org/) ⚠️ VERIFY URL | Prompt injection and other risks |
