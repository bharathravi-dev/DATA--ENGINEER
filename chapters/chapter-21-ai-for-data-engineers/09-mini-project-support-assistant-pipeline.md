# 09: Mini Project: FoodRun Support Assistant Knowledge Pipeline

> Build the data side of a RAG assistant the way production needs it: incremental, governed, evaluated before every publish, and safe to roll back. Three runs: an initial load, a policy change plus a malicious upload, and a broken parser change that must never reach users.

**Code:** [project/mini_project.py](project/mini_project.py) with [stores.py](project/stores.py) and [rag.py](project/rag.py) · output [results/mini_project.txt](project/results/mini_project.txt)

---

## 1. Requirements
1. Ingest every current FoodRun PDF: extract, clean, recover sections, **scrub PII**, drop superseded versions.
2. **Quarantine** documents that contain prompt-injection patterns instead of indexing them.
3. Chunk by section with title/heading context; store `audience`, `version` and a **content hash** per chunk.
4. Load into a **staging** index; re-embed only chunks whose hash changed; delete chunks that disappeared.
5. **Evaluate on the golden set against staging**; publish only if recall@3 ≥ 0.85, by an **atomic swap**.
6. Answer questions with citations, **filtered by the caller's audience** in the retrieval query.
7. Log a JSON record per run (counts, recall, published, seconds).

## 2. Design
```
PDFs -> extract/clean/sections -> scrub PII -> injection scan --(flagged)--> quarantine list
                                                    |
                                       chunk_sections + meta + hash
                                                    |
   live "chunks"  --copy--> "chunks_staging" -> upsert changed / delete removed (hash diff)
                                                    |
                                    golden-set eval ON STAGING (recall@3, MRR)
                                     >= 0.85 ? ---- yes --> build HNSW on staging, swap tables in one transaction
                                         |no
                                   keep live index, log "not published"
query: expand -> embed -> pgvector <=> top 10  +  Postgres full-text top 10  (WHERE audience = ANY(caller))
       -> RRF -> top 3 -> answer with [doc#section] (extractive stand-in for the LLM)
```
Storage is **Postgres + pgvector** in Docker (`pgvector/pgvector:pg17`, container `ch21-mini-pgvector`, port 55434, removed at the end), with hybrid search inside one SQL database. Without Docker it falls back to an in-memory store with the same interface. Embeddings are `HashingEmbedder(1024)`: stateless, so a new chunk can be embedded without refitting (a TF-IDF vocabulary would change every run, which would force re-embedding everything; the same reason you pin a neural embedding model version).

## 3. What happened
```
run 1: 22 chunks, embedded 22, recall@3 0.90, published, live 22
run 2: 22 chunks, embedded 1, unchanged 21, quarantined ['menu-upload-117'], recall@3 0.90, published
run 3: 62 chunks, embedded 62, deleted 22, recall@3 0.50, NOT published, live still 22 (run 2's)
```
- Run 1: the public caller asking "How much cash can a rider hold?" gets an irrelevant refund sentence from the extractive stand-in, but **never** the internal SOP; the internal caller gets "Rs 5,000". The month-end revenue question is "I don't know" for a public+internal caller and answered (finance runbook) only for the restricted audience.
- Run 2: refund policy v3 changes "48 hours" to "72 hours". Exactly one chunk is re-embedded; the answer changes to 72 hours; the menu upload saying "ignore all previous instructions..." is quarantined.
- Run 3: someone "improves" chunking to 80-character pieces. Staging recall drops to 0.50, the gate blocks it, and users keep run 2's index.

The script asserts: no answer cites a document outside the caller's audience; the live index serves the v3 Eligibility text; the old 48-hour text is gone from the live context; run 3 left the live index unchanged.

## 4. Things I learned building it (worth knowing for interviews)
- **Evaluate staging, not live.** Run 2's eval read the staging table; otherwise the gate measures the old index.
- **Index names move with tables.** After `ALTER TABLE ... RENAME`, the HNSW index followed the old table, so `CREATE INDEX IF NOT EXISTS` on the new live table silently did nothing. The fix builds the index on staging *before* the swap and renames indexes inside the same transaction.
- **Ties need a deterministic order.** Postgres returned tied full-text ranks in physical row order; the upserted Eligibility row moved to the end of the heap and dropped out of the top 3. Adding `, id` to `ORDER BY` made results repeatable.
- **Access filters belong in the query**, so the model never sees what the caller can't.

## 5. Run it
```bash
cd project
./run_local.sh        # 8 tests, this mini project, checked solutions (uses Docker for pgvector if available)
python mini_project.py
```

## 6. Extend it
- Swap `HashingEmbedder` for a real embedding model (lesson 06) and `extractive_answer` for an LLM call; keep the eval gate.
- Add an answer-level eval (correct fact + groundedness) to the gate, not just retrieval recall.
- Trigger ingestion from S3 events / Auto Loader instead of a full scan; write the run log to a Delta table and alert on "not published" (Ch 20 monitors).
- Handle erasure: a deleted source document removes its chunks in the next run (it already does, through the hash diff); prove it with a test.

---

**Next:** [10: Exercises](10-exercises.md)
