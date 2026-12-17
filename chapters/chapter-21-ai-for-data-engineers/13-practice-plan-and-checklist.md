# 13: Practice Plan and Checklist

## 6-day plan (about 1.5–2 hours a day)
| Day | Do | Done when |
|---|---|---|
| 1 | Lessons 01–02; lab 01 and lab 05 | You can draw both RAG pipelines and explain tokens/cost/temperature without notes |
| 2 | Lesson 03; lab 02; exercises 5, 8 | Your PAN/Aadhaar scrubber passes; you broke and fixed the parser test |
| 3 | Lesson 04; lab 03; exercises 7, 9, 10 | You can explain why the 1.00 recall is optimistic and report a held-out number |
| 4 | Lesson 05; lab 04 (Docker); exercises 12, 13 | You can choose ANN settings for a recall target and explain pgvector's filter caveat |
| 5 | Lessons 06–08; labs 06–07; exercises 15–17, 19 | You caught every bug in lab 06 by hand; you can explain the leaky feature and MLflow aliases |
| 6 | Lesson 09 mini project; exercises 18, 20, 21; interview questions | `./run_local.sh` passes; you can walk through the mini project design in 5 minutes |

## Roadmap checklist (Chapter 21)
- [ ] LLM basics: tokens, prompts, embeddings → [01](01-llm-basics-tokens-prompts-embeddings.md)
- [ ] **RAG architecture:** chunking → embeddings → vector DB → retrieval → generation → [02](02-rag-architecture.md), [04](04-chunking-and-retrieval-evaluation.md), [09](09-mini-project-support-assistant-pipeline.md)
- [ ] Vector databases: Databricks Vector Search, Pinecone, pgvector, FAISS → [05](05-vector-databases.md)
- [ ] Data engineering for AI: preparing and cleaning unstructured data (PDFs, docs) → [03](03-unstructured-data-prep.md)
- [ ] Cloud AI services: Bedrock / AI Foundry / Vertex AI → [06](06-cloud-ai-services.md)
- [ ] Using AI assistants for SQL and PySpark productivity → [07](07-ai-assistants-for-sql-and-pyspark.md)
- [ ] ➕ Feature stores and MLOps awareness (MLflow) → [08](08-feature-stores-and-mlops.md)

## Self-check before moving on
- [ ] I can explain RAG end to end, including where it fails and the fix for each failure
- [ ] I measured chunking and retrieval choices with recall@k and MRR, and I know the held-out rule
- [ ] I can compare FAISS, pgvector, Pinecone and Databricks Vector Search and pick one for a scenario
- [ ] I know the calls and the security/cost concerns for Bedrock, AI Foundry and Vertex AI
- [ ] I validate assistant-written SQL with a schema check, a read-only role and a test
- [ ] I can explain training/serving skew, point-in-time joins, MLflow aliases and PSI

Next: [Chapter 22: Data Engineering System Design](../chapter-22-system-design/README.md)
