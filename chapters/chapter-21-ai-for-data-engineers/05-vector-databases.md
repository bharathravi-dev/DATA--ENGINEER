# 05: Vector Databases: FAISS, pgvector, Pinecone, Databricks Vector Search

> A vector database stores embeddings and finds the nearest ones fast, filtered by metadata. Picking one is mostly a data-platform decision: where does the source data live, how fresh must the index be, who's allowed to see what, and who runs it.

## What you'll learn
- Exact vs approximate nearest neighbour search: Flat, IVF, HNSW, PQ
- Tuning recall vs latency (nprobe, efSearch)
- pgvector: vectors, filters and SQL in one place
- Managed options: Pinecone, Databricks Vector Search, OpenSearch, Azure AI Search, Vertex AI Vector Search
- How to choose

**Lab:** [project/labs/lab_04_vector_databases.py](project/labs/lab_04_vector_databases.py) · output [results/labs/lab_04_vector_databases.txt](project/results/labs/lab_04_vector_databases.txt) (part 2 needs Docker: it starts `pgvector/pgvector:pg17` on port 55433 and removes it afterwards)

---

## 1. Exact vs approximate
Exact (**Flat**) search compares the query with every vector: perfect recall, cost grows linearly. **ANN** (approximate nearest neighbour) indexes trade a little recall for big speedups. FAISS on 50,000 random 128-dim vectors:
```
Flat (exact)                   query  0.182 ms  recall@10 1.000
IVF (256 lists)  nprobe=1      query  0.006 ms  recall@10 0.916
IVF (256 lists)  nprobe=8      query  0.011 ms  recall@10 1.000
HNSW (M=32)      efSearch=16   query  0.006 ms  recall@10 0.973
HNSW (M=32)      efSearch=64   query  0.011 ms  recall@10 0.993
```
| Index | Idea | Knobs |
|---|---|---|
| **IVF** | cluster vectors into lists (k-means); search only the closest `nprobe` lists | `lists` at build, `nprobe` at query |
| **HNSW** | a layered graph of neighbours; greedy walk from the top layer | `M`, `ef_construction` at build, `efSearch` at query |
| **PQ** (product quantization) | compress vectors into short codes; often IVF+PQ | code size: memory vs accuracy |
| DiskANN and friends | graph index on SSD for billions of vectors | |

Rules of thumb: under ~100k vectors, Flat is often fast enough. HNSW is the default in most databases (fast, good recall, but memory-hungry and slower to build). Tune the query knob against a recall target on your own data, exactly like lesson 04.

## 2. pgvector
Postgres with the `vector` extension: vectors live in a table **next to their metadata**, so filters, joins, transactions, backups and access control are the ones you already run.
```sql
CREATE EXTENSION vector;
CREATE TABLE chunks (id text PRIMARY KEY, doc_id text, section text, audience text, text text, embedding vector(48));
CREATE INDEX ON chunks USING hnsw (embedding vector_cosine_ops);

SELECT doc_id, section, 1 - (embedding <=> $1) AS cosine
FROM chunks
WHERE audience = ANY($2)                 -- the caller's entitlements
ORDER BY embedding <=> $1                -- <=> cosine distance, <-> L2, <#> negative inner product
LIMIT 3;
```
The lab asks the finance question with `audience = ['public']` and gets only refund-policy chunks (similarities ≈ 0: nothing relevant is visible to that caller), then with all audiences and gets `finance-close#Timeline` at 0.907. `EXPLAIN` shows the HNSW index scan.

Know the filter caveat: with an ANN index, Postgres walks the index for the nearest candidates **then** applies the `WHERE`; a very selective filter can return fewer than `LIMIT` rows. Fixes: raise `hnsw.ef_search`, iterative index scans in newer pgvector versions ⚠️ VERIFY, partial indexes per audience, or partitioning by tenant.

The mini project uses pgvector with **hybrid search** in one database: vector `<=>` plus Postgres full-text (`to_tsvector`/`ts_rank_cd`), fused with RRF.

## 3. Managed vector search
| Service | Fits when | Notes |
|---|---|---|
| **Databricks Vector Search** | your chunks are Delta tables in Unity Catalog | Delta Sync index updates from a table with Change Data Feed; can compute embeddings with a serving endpoint; UC permissions; hybrid search ⚠️ VERIFY features |
| **Pinecone** | a dedicated, serverless vector service | namespaces per tenant, metadata filters, hybrid (sparse + dense) |
| **pgvector** (RDS, Aurora, Azure Database for PostgreSQL, Cloud SQL, AlloyDB) | you already run Postgres; up to tens of millions of vectors | one system, SQL, transactions |
| **OpenSearch / Elasticsearch** | you already run search; strong BM25 + kNN hybrid | Amazon OpenSearch Serverless vector collections |
| **Azure AI Search** | Azure stack, Foundry integration | integrated vectorisation, semantic ranker |
| **Vertex AI Vector Search** | GCP, very large scale | ScaNN-based |
| Weaviate, Qdrant, Milvus, Chroma, LanceDB | open source, self-host or cloud | LanceDB stores vectors in Lance files on object storage |

```python
# ⚠️ NOT RUN: Databricks Vector Search, Delta Sync index (needs a workspace)
from databricks.vector_search.client import VectorSearchClient
vsc = VectorSearchClient()
vsc.create_delta_sync_index(endpoint_name="foodrun-vs", index_name="ai.policy_chunks_idx",
    source_table_name="ai.policy_chunks", primary_key="id", pipeline_type="TRIGGERED",
    embedding_source_column="text", embedding_model_endpoint_name="databricks-gte-large-en")
idx.similarity_search(query_text="refund window", columns=["id", "text"], filters={"audience": "public"}, num_results=3)
```

## 4. Choosing
Ask, in this order:
1. **Where is the source of truth?** If chunks are Delta tables, Databricks Vector Search syncs from them; if the app is on Postgres, pgvector. Fewer copies, fewer sync bugs.
2. **Scale and latency**: vectors × dimensions × 4 bytes (+ index overhead, ~1.5–2× for HNSW). 10M × 1024 ≈ 40 GB raw.
3. **Filtering and access control**: per-user ACLs, tenants, versions. Test filtered recall, not just unfiltered.
4. **Freshness**: how fast must a changed document show up? Streaming upserts vs nightly rebuilds.
5. **Hybrid search** needed? (Usually yes for ids, codes and names.)
6. **Operations and cost**: managed vs self-hosted, backups, multi-region.
Interview answer in one line: *"Start with what's already in the stack (pgvector or the lakehouse's vector search); move to a dedicated service when scale, latency or filtering needs prove it."*

## 5. Operating an index
- **Blue/green rebuilds**: build a new index (new embedding model, new chunking), evaluate it, then switch an alias; keep the old one for rollback. The mini project does this with a staging table swap.
- **Deletes**: removed documents and erasure requests must delete vectors too; soft-deletes in some ANN indexes need compaction.
- **Monitoring**: query latency, empty-result rate, top score distribution (a drop means drift or a broken embedding), index freshness lag.

## Check yourself
1. Why does HNSW recall drop with a low `efSearch`?
2. What happens to a pgvector ANN query with a very selective `WHERE` clause?
3. Your chunks live in Delta tables in Unity Catalog. Which vector search do you start with, and why?
4. Estimate memory for 5M chunks with 768-dim float32 embeddings and an HNSW index.

---

**Next:** [06: Cloud AI Services: Bedrock, Azure AI Foundry, Vertex AI](06-cloud-ai-services.md)
