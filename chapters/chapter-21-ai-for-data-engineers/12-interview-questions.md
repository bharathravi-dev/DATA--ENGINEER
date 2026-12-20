# 12: Interview Questions

## Fundamentals
1. **What is a token, and why do data engineers care?** The unit models read and bill by. Budgets, context limits and latency are all in tokens; ids, numbers and non-English text cost more per word.
2. **What's an embedding?** A vector representation of text where similar meaning lands close together (cosine similarity). Used for semantic search, RAG, clustering, deduplication.
3. **Why use temperature 0 in pipelines?** Most repeatable, most likely output; you're extracting or answering, not being creative. Still test properties, because reruns can differ slightly.
4. **What is RAG and why not just fine-tune?** Retrieve relevant company text and put it in the prompt. Data changes without retraining, answers cite sources, access control per document. Fine-tuning changes behaviour/style, not knowledge you need to keep current.
5. **Walk me through a RAG ingestion pipeline.** Sources → parse → clean → PII scrub → version/ACL metadata → chunk with context → hash → embed (pinned model) → upsert into staging index → evaluate → publish → monitor freshness.

## Data preparation and retrieval
6. **What goes wrong parsing PDFs?** Headers/footers mid-text, broken lines and hyphenation, lost headings, flattened tables, scanned pages needing OCR. Measure the parser against known documents.
7. **How do you choose a chunk size?** By measurement on a golden set: recall@k and MRR. Prefer structure-aware chunks with a title/heading prefix; parent-child for precise retrieval with full context.
8. **Dense vs BM25 vs hybrid?** Dense handles paraphrase; BM25 handles exact terms (ids, codes, names); hybrid with RRF is usually best and robust.
9. **How do you evaluate retrieval?** Golden questions with the expected chunk/answer phrase; recall@k, MRR; a held-out set you never tune on; look at misses by hand.
10. **Retrieval recall is high but answers are wrong. What now?** It's the generation side: prompt, chunk order, too much context, model choice. Evaluate answers separately (correctness, groundedness).
11. **What's reranking?** A cross-encoder scores (question, chunk) pairs for the top 20–50 candidates; much more accurate than vector similarity, too slow for the whole corpus.

## Vector databases
12. **HNSW vs IVF?** HNSW: graph, fast, high recall, memory-hungry, tune efSearch. IVF: clusters, tune nprobe, cheaper to build; with PQ for compression.
13. **When would you pick pgvector over Pinecone?** Already on Postgres, up to tens of millions of vectors, need joins/transactions/existing access control. Dedicated service when scale, latency or filtering needs outgrow it.
14. **How do you do access control in RAG?** Store ACL/audience metadata on every chunk and filter in the retrieval query by the caller's entitlements. Never rely on the prompt.
15. **How do you update the index when documents change?** Content hashes: re-embed changed chunks, delete removed ids, build in staging, evaluate, swap atomically. Full rebuild (blue/green) when the embedding model or chunking changes.

## Safety, cost and operations
16. **What is prompt injection and how do you defend against it?** Instructions hidden in retrieved or user-supplied text. Layers: scan at ingestion, separate untrusted sources, delimit context as data, least-privilege tools with human approval, red-team tests.
17. **How do you stop hallucinated answers?** "Answer only from context" rule, a relevance threshold that returns "I don't know" without calling the model, citations, groundedness checks, eval on unanswerable questions.
18. **How do you control LLM cost in a pipeline?** Fewer better chunks, shorter outputs, smaller models where they pass the eval, batch inference, caching by input hash, token logging per use case with budgets.
19. **What do you log for every model call?** Prompt version, model id, chunk ids, tokens in/out, latency, answer, feedback; PII masked.
20. **How would you classify 2M tickets with an LLM?** Batch job: JSONL in object storage, idempotent ids, validate outputs, MERGE results, retries for missing ids, cost estimate before running.

## Assistants, features and MLOps
21. **How do you use AI assistants safely for SQL?** Give schema, sample values, grain and rules; parse, schema-check, read-only role, test against trusted numbers. Biggest risk: plausible joins that fan out.
22. **What is training/serving skew?** Features computed differently (or with future data) in training than in production; offline metrics look great, production is worse. Fix: point-in-time joins, one feature definition for both (feature store).
23. **What does a feature store give you?** Timestamped feature tables, point-in-time training sets, an online store for low-latency serving with the same definitions, discovery and lineage.
24. **What's MLflow used for?** Tracking runs (params, metrics, artifacts), packaging models, a registry with versions and aliases; promotion/rollback by moving an alias. Also tracing and evaluation for GenAI apps.
25. **How do you detect model drift?** Monitor feature distributions (PSI), prediction distributions and outcomes when labels arrive; alert and retrain on thresholds.

## Rapid-fire
- Cosine similarity of normalised vectors = ? *Dot product.*
- 1M chunks × 1024 float32 dims ≈ ? *4 GB raw.*
- RRF score for ranks 1 and 4 (k=60)? *1/61 + 1/64 ≈ 0.032.*
- pgvector cosine distance operator? *`<=>`.*
- Change the embedding model: what must you do? *Re-embed everything; never mix models in one index.*
- PSI 0.3? *Investigate / retrain.*
- Bedrock's API for chat across models? *Converse.*
- Databricks Vector Search syncs from? *A Delta table with Change Data Feed.*

---

**Next:** [13: Practice Plan and Checklist](13-practice-plan-and-checklist.md)
