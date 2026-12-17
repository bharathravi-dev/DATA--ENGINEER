# Chapter 21 project: FoodRun RAG and ML labs

| File | What |
|---|---|
| [corpus.py](corpus.py) | FoodRun's six policy documents, the 20-question golden set, unanswerable questions; `make_pdfs()` renders real PDFs |
| [rag.py](rag.py) | extraction, cleaning, sections, PII scrub, chunkers, embedders (TF-IDF, LSA, hashing), FAISS/BM25/hybrid retriever, glossary query rewriting, prompt, extractive answerer, evaluation; Bedrock calls (NOT RUN) |
| [stores.py](stores.py) | `PgStore` (Postgres + pgvector in Docker, hybrid vector + full-text search, staging/publish swap) and `MemoryStore` (same interface) |
| [common.py](common.py) | paths, `load_docs()` |
| [labs/](labs/) | lab 01 tokens/prompts/embeddings · 02 unstructured data prep · 03 chunking and retrieval · 04 vector databases · 05 RAG end to end · 06 AI assistant SQL checks · 07 features and MLflow |
| [mini_project.py](mini_project.py) | eval-gated, incremental, access-filtered ingestion pipeline (3 runs) |
| [tests/test_rag.py](tests/test_rag.py) | 8 tests: PDF round trip, PII, chunk overlap, quality gate, refusals, access filter, staging isolation, hashing |
| [solutions/solutions.py](solutions/solutions.py) | checked solutions for exercises 5, 7, 9, 12, 16, 18 |
| [results/](results/) | outputs from the run on 2026-12-15 |

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
./run_labs.sh      # all labs -> results/labs/
./run_local.sh     # tests, mini project, solutions -> results/
```
Generated files go to `work/` (PDFs, chunks.jsonl, mlflow.db, mlruns/), which is git-ignored and safe to delete.
Docker is used for `pgvector/pgvector:pg17` (lab 04 on port 55433, mini project on port 55434); both containers are removed when the script ends.
Set `MLFLOW_DISABLE_TELEMETRY=true` if your network blocks MLflow's telemetry host (the run scripts do).
