# Qdrant Commands (REST & Python)

> **What it is:** an open-source **vector database** written in Rust. It stores **points**: each point has an id, one or more **vectors** (embeddings) and a JSON **payload**. It answers "which points are *closest* to this vector?", and it can filter on the payload during that search. It's used for semantic search, recommendations, image search and RAG (giving an LLM the most relevant chunks of your documents).
> **As a data engineer** you'll build the pipeline that chunks text, calls an embedding model, upserts the vectors with their payload, and keeps Qdrant in step when the source rows change or get deleted.
> **Managed:** Qdrant Cloud runs on AWS, Azure and GCP. Its free tier is a single node with 0.5 vCPU, 1 GB RAM and 4 GB disk, and no high availability. A free cluster is suspended after 1 week unused and deleted after 4 weeks inactive. Similar products: Pinecone (managed only), Weaviate, Milvus / Zilliz, Chroma, and [pgvector](../pgvector/01-commands.md) inside PostgreSQL.
> Practice data: the examples use five dishes from the FoodRun `menu_items` table (the same toy vectors as lesson 01). Real embeddings have 384–3,072 numbers; here each dish gets **3** made-up numbers so you can read them: `[curry, crispy breakfast, sweet]`.
> Official docs: https://qdrant.tech/documentation/ · Last verified: 2026-12-12 against the Qdrant docs (collections, indexing, snapshots, hybrid queries, multitenancy, points, Cloud) and the qdrant-spark README. Items still marked ⚠️ VERIFY were not confirmed.

---

## 1. The data model
```
 collection "dishes"   (vector size 3, distance Cosine)
 ├── point id 4   vector [0.1, 0.9, 0.0]   payload {"name":"Masala Dosa",      "veg":true,  "price":90,  "restaurant_id":2}
 ├── point id 14  vector [0.2, 0.9, 0.1]   payload {"name":"Ghee Roast Dosa",  "veg":true,  "price":120, "restaurant_id":5}
 ├── point id 3   vector [0.0, 0.1, 0.9]   payload {"name":"Double Ka Meetha", "veg":true,  "price":99,  "restaurant_id":1}
 ├── point id 8   vector [0.8, 0.0, 0.1]   payload {"name":"Dal Makhani",      "veg":true,  "price":249, "restaurant_id":3}
 └── point id 7   vector [0.9, 0.0, 0.1]   payload {"name":"Butter Chicken",   "veg":false, "price":349, "restaurant_id":3}
```
| Term | Meaning | SQL analogy |
|---|---|---|
| **Collection** | A named set of points; every vector in it has the same size and distance | A table |
| **Point** | One record: `id` + vector(s) + payload | A row |
| **Id** | An unsigned integer **or** a UUID; nothing else | Primary key |
| **Vector** | A list of floats from an embedding model | A `VECTOR(n)` column |
| **Payload** | Any JSON object stored with the point; filterable | The other columns |
| **Distance** | How "close" is measured: `Cosine`, `Dot`, `Euclid`, `Manhattan` | — |

**Why not just SQL?** `LIKE '%sweet%'` finds dish names that *contain* "sweet". A vector search for the embedding of "something sweet after dinner" finds Double Ka Meetha, whose name shares no word with the question. To do that quickly over millions of points, Qdrant builds an **HNSW** graph index and does **approximate nearest neighbour (ANN)** search: very fast, and usually (not always) returns the exact top results.

---

## 2. When to use Qdrant
| ✅ Good fit | ❌ Poor fit |
|---|---|
| "Find similar" over text, images or products, using embeddings | Exact lookups, joins, totals: use SQL |
| RAG: fetch the top-k chunks for an LLM prompt, filtered by tenant, language or date | Your source of truth: keep the real rows in OLTP/lakehouse and treat Qdrant as a rebuildable index |
| Tens of millions of vectors with heavy payload filters, scaled apart from your OLTP database | A few million vectors when you already run PostgreSQL: [pgvector](../pgvector/01-commands.md) is often enough |

---

## 3. Running Qdrant
```bash
docker run -d --name qdrant -p 6333:6333 -p 6334:6334 \
  -v "$(pwd)/qdrant_storage:/qdrant/storage" qdrant/qdrant
# REST API + web dashboard: http://localhost:6333/dashboard      gRPC (faster for bulk loads): localhost:6334

curl -s http://localhost:6333/                 # version info
curl -s http://localhost:6333/collections      # list collections
```
Turn on an API key for anything beyond your laptop: `-e QDRANT__SERVICE__API_KEY=<secret>`, then send the header `api-key: <secret>` on every call. Any setting in `config.yaml` can be set this way with `QDRANT__SECTION__KEY`.

In Python tests you don't need a server: `QdrantClient(":memory:")` runs a local in-process version of the same API (section 9).

---

## 4. Collections
```bash
# Create: vector size must match your embedding model (3 here; e.g. 384 for all-MiniLM-L6-v2, 1536 for text-embedding-3-small)
curl -X PUT http://localhost:6333/collections/dishes -H 'Content-Type: application/json' -d '{
  "vectors": { "size": 3, "distance": "Cosine" }
}'

curl -s http://localhost:6333/collections/dishes        # status, points_count, config
curl -X DELETE http://localhost:6333/collections/dishes # drop it
```
**Named vectors:** a point can carry several vectors, each with its own size and distance (e.g. one for the dish name, one for the photo):
```json
{ "vectors": { "text":  { "size": 384, "distance": "Cosine" },
               "image": { "size": 512, "distance": "Cosine" } } }
```
Queries then say which one with `"using": "text"`.

**Aliases** let you rebuild into a new collection and switch readers over in one step (blue/green reindex):
```bash
curl -X POST http://localhost:6333/collections/aliases -H 'Content-Type: application/json' -d '{
  "actions": [ { "delete_alias": { "alias_name": "dishes_live" } },
               { "create_alias": { "collection_name": "dishes_v2", "alias_name": "dishes_live" } } ]
}'
```

---

## 5. Points: upsert, read, update, delete ⭐
```bash
# Upsert = insert or overwrite by id. ?wait=true returns after the write is applied (handy in scripts and tests)
curl -X PUT 'http://localhost:6333/collections/dishes/points?wait=true' -H 'Content-Type: application/json' -d '{
  "points": [
    {"id": 4,  "vector": [0.1, 0.9, 0.0], "payload": {"name": "Masala Dosa",      "veg": true,  "price": 90,  "restaurant_id": 2}},
    {"id": 14, "vector": [0.2, 0.9, 0.1], "payload": {"name": "Ghee Roast Dosa",  "veg": true,  "price": 120, "restaurant_id": 5}},
    {"id": 3,  "vector": [0.0, 0.1, 0.9], "payload": {"name": "Double Ka Meetha", "veg": true,  "price": 99,  "restaurant_id": 1}},
    {"id": 8,  "vector": [0.8, 0.0, 0.1], "payload": {"name": "Dal Makhani",      "veg": true,  "price": 249, "restaurant_id": 3}},
    {"id": 7,  "vector": [0.9, 0.0, 0.1], "payload": {"name": "Butter Chicken",   "veg": false, "price": 349, "restaurant_id": 3}}
  ]
}'

curl -s http://localhost:6333/collections/dishes/points/4                      # one point by id

# Scroll = page through points (optionally filtered), no vector needed. Use next_page_offset from the reply to continue
curl -X POST http://localhost:6333/collections/dishes/points/scroll -H 'Content-Type: application/json' -d '{
  "filter": { "must": [ { "key": "restaurant_id", "match": { "value": 3 } } ] },
  "limit": 10, "with_payload": true, "with_vector": false
}'

curl -X POST http://localhost:6333/collections/dishes/points/count -H 'Content-Type: application/json' -d '{"exact": true}'

# Change payload only (merge keys); the vector is untouched
curl -X POST http://localhost:6333/collections/dishes/points/payload -H 'Content-Type: application/json' -d '{
  "payload": { "price": 95 }, "points": [4]
}'

# Delete by id, or by filter (e.g. everything from a restaurant that left FoodRun)
curl -X POST 'http://localhost:6333/collections/dishes/points/delete?wait=true' -H 'Content-Type: application/json' -d '{"points": [7]}'
curl -X POST 'http://localhost:6333/collections/dishes/points/delete?wait=true' -H 'Content-Type: application/json' -d '{
  "filter": { "must": [ { "key": "restaurant_id", "match": { "value": 3 } } ] }
}'
```

---

## 6. Search: the query API ⭐
```bash
# Top 2 dishes closest to the embedding of "crispy South Indian breakfast"
curl -X POST http://localhost:6333/collections/dishes/points/query -H 'Content-Type: application/json' -d '{
  "query": [0.1, 0.95, 0.05],
  "limit": 2,
  "with_payload": true
}'
# → Masala Dosa (score ≈ 0.999), Ghee Roast Dosa (≈ 0.992)

# Same idea with a payload filter: veg only, under ₹300. The filter is applied DURING the search, so you still get `limit` results
curl -X POST http://localhost:6333/collections/dishes/points/query -H 'Content-Type: application/json' -d '{
  "query": [0.95, 0.05, 0.1],
  "filter": { "must": [ { "key": "veg",   "match": { "value": true } },
                        { "key": "price", "range": { "lte": 300 } } ] },
  "limit": 2, "with_payload": true
}'
# → Dal Makhani first; Butter Chicken is skipped by the filter

# "More like this one": pass a point id instead of a vector
curl -X POST http://localhost:6333/collections/dishes/points/query -H 'Content-Type: application/json' -d '{"query": 4, "limit": 3}'

# Keep only good matches
#   add  "score_threshold": 0.8   (for Cosine/Dot: higher = closer; for Euclid: lower = closer)
```
The `/points/query` endpoint arrived in Qdrant 1.10. Older code uses `POST /collections/<name>/points/search` with `"vector": [...]` instead of `"query"`; it still works but the docs steer you to `query`.

### Filter cheat sheet
| Meaning | Filter JSON |
|---|---|
| AND | `"must": [cond, cond]` |
| OR | `"should": [cond, cond]` |
| NOT | `"must_not": [cond]` |
| Equals | `{"key": "veg", "match": {"value": true}}` |
| IN list | `{"key": "restaurant_id", "match": {"any": [2, 5]}}` |
| NOT IN list | `{"key": "restaurant_id", "match": {"except": [3]}}` |
| Range | `{"key": "price", "range": {"gte": 100, "lt": 300}}` |
| Nested key | `{"key": "restaurant.city", "match": {"value": "Bangalore"}}` |
| Field is empty / missing | `{"is_empty": {"key": "tags"}}` |
| By id | `{"has_id": [3, 4]}` |

---

## 7. Indexes: payload index & HNSW
```bash
# Index every payload field you filter on. Without it, filtered search gets slow on big collections
curl -X PUT http://localhost:6333/collections/dishes/index -H 'Content-Type: application/json' -d '{"field_name": "veg", "field_schema": "bool"}'
curl -X PUT http://localhost:6333/collections/dishes/index -H 'Content-Type: application/json' -d '{"field_name": "price", "field_schema": "integer"}'
curl -X PUT http://localhost:6333/collections/dishes/index -H 'Content-Type: application/json' -d '{"field_name": "restaurant_id", "field_schema": "integer"}'
# field_schema: keyword | integer | float | bool | geo | datetime | text (full-text) | uuid
```
**HNSW** settings are given at create time (or changed later with `PATCH /collections/<name>`):
```json
{ "vectors": { "size": 384, "distance": "Cosine" },
  "hnsw_config": { "m": 16, "ef_construct": 100 } }
```
| Knob | Where | Higher means |
|---|---|---|
| `m` | collection | More links per node: better recall, more memory |
| `ef_construct` | collection | Better graph, slower indexing |
| `hnsw_ef` | query: `"params": {"hnsw_ef": 128}` | Better recall, slower query |
| `exact` | query: `"params": {"exact": true}` | Brute force; use it to **measure** how good ANN recall is |

Small segments are searched by brute force until they pass `indexing_threshold` (in `optimizers_config`), so a freshly loaded collection may show `status: yellow` while it builds the index. The threshold is measured in **kilobytes** (1 KB is about one 256-number vector). The docs' example is `{"optimizers_config": {"indexing_threshold": 10000}}`; in the server config file it is `indexing_threshold_kb: 10000`.

---

## 8. Memory, quantization & storage
Vectors use a lot of RAM: 1 million × 1,536 float32 numbers ≈ **6 GB** before the index.
```json
{ "vectors": { "size": 1536, "distance": "Cosine", "on_disk": true },
  "quantization_config": { "scalar": { "type": "int8", "quantile": 0.99, "always_ram": true } },
  "on_disk_payload": true }
```
- **Scalar (int8) quantization** keeps a 4× smaller copy in RAM for the fast first pass; full vectors stay on disk.
- **Rescoring** re-ranks the shortlist with full vectors: `"params": {"quantization": {"rescore": true, "oversampling": 2.0}}` in the query.
- **Binary** and **product** quantization shrink further (up to 32× for binary) with more recall loss; test on your own data.

**Snapshots** (backups of one collection):
```bash
curl -X POST http://localhost:6333/collections/dishes/snapshots     # create; reply gives the file name
curl -s      http://localhost:6333/collections/dishes/snapshots     # list
```
Restore:
```bash
# Upload a snapshot file into a (new) collection
curl -X POST "http://localhost:6333/collections/dishes/snapshots/upload?priority=snapshot" \
     -H "Content-Type: multipart/form-data" -F "snapshot=@dishes.snapshot"

# Or recover from a URL the server can reach (self-hosted only; Qdrant Cloud doesn't support this)
curl -X PUT http://localhost:6333/collections/dishes/snapshots/recover \
     -H "Content-Type: application/json" \
     -d '{"location": "http://backup-host/dishes.snapshot", "priority": "snapshot"}'
```
`priority` can be `replica` (the default: existing data wins), `snapshot` (the snapshot wins; use it for a new collection or a migration) or `no_sync`. A snapshot restores only on the same or the next minor Qdrant version.

---

## 9. Python: qdrant-client ⭐
```bash
pip install qdrant-client
```
```python
from qdrant_client import QdrantClient, models

client = QdrantClient(url="http://localhost:6333")      # or QdrantClient(":memory:") in tests, api_key="..." for Cloud

client.create_collection(
    collection_name="dishes",
    vectors_config=models.VectorParams(size=3, distance=models.Distance.COSINE),
)
client.create_payload_index("dishes", field_name="veg", field_schema=models.PayloadSchemaType.BOOL)

dishes = [  # (item_id, vector, payload) from FoodRun menu_items
    (4,  [0.1, 0.9, 0.0], {"name": "Masala Dosa",      "veg": True,  "price": 90}),
    (14, [0.2, 0.9, 0.1], {"name": "Ghee Roast Dosa",  "veg": True,  "price": 120}),
    (3,  [0.0, 0.1, 0.9], {"name": "Double Ka Meetha", "veg": True,  "price": 99}),
    (8,  [0.8, 0.0, 0.1], {"name": "Dal Makhani",      "veg": True,  "price": 249}),
    (7,  [0.9, 0.0, 0.1], {"name": "Butter Chicken",   "veg": False, "price": 349}),
]
client.upsert("dishes", points=[models.PointStruct(id=i, vector=v, payload=p) for i, v, p in dishes], wait=True)

hits = client.query_points(
    collection_name="dishes",
    query=[0.95, 0.05, 0.1],                       # in real life: model.encode("rich, creamy curry")
    query_filter=models.Filter(must=[models.FieldCondition(key="veg", match=models.MatchValue(value=True))]),
    limit=2,
).points
for h in hits:
    print(h.id, round(h.score, 3), h.payload["name"])
```
**Bulk loads:** `client.upload_points("dishes", points=..., batch_size=256, parallel=4)` batches and retries for you. It is available from client v1.7.1 and replaces the deprecated `upload_records`; the docs suggest 64–256 points per batch. Use `QdrantClient(url=..., prefer_grpc=True)` for faster big loads over port 6334.

**Real embeddings:** any model works; you store what it returns. For example `sentence-transformers` (`SentenceTransformer("all-MiniLM-L6-v2").encode(texts)` → 384 numbers) or an embeddings API. Always embed queries with the **same model** used for the stored points.

---

## 10. Hybrid search (dense + keyword)
Embeddings are weak at exact words (codes, names like "SKU-1029"). Hybrid search combines a dense vector search with a sparse keyword-style search and merges the two lists:
```json
// collection: dense + sparse vectors
{ "vectors": { "dense": { "size": 384, "distance": "Cosine" } },
  "sparse_vectors": { "keywords": {} } }

// query: run both, fuse with Reciprocal Rank Fusion
{ "prefetch": [ { "query": [0.1, 0.95, 0.05, "..."], "using": "dense", "limit": 20 },
                { "query": { "indices": [17, 942], "values": [0.8, 0.4] }, "using": "keywords", "limit": 20 } ],
  "query": { "rrf": {} },
  "limit": 5 }
```
Hybrid (`prefetch`) queries need v1.10.0+. On v1.16.0+ you can set the RRF constant: `"query": { "rrf": { "k": 60 } }`.

The sparse vector (`indices` = token ids, `values` = weights) comes from a model such as BM25 or SPLADE (e.g. the `fastembed` library). For BM25, let Qdrant apply the IDF part by creating the sparse vector with `"sparse_vectors": { "keywords": { "modifier": "idf" } }` (Python: `models.SparseVectorParams(modifier=models.Modifier.IDF)`). Qdrant's current docs also offer BM25 through a full-text payload index and recommend that route; see the hybrid-queries page.

---

## 11. Data-engineering patterns
- **Id = source key.** Use the source primary key (`item_id`) or a UUID derived from it (`uuid5(namespace, "menu_items:4")`). Then re-running a load **upserts** instead of duplicating.
- **Store a content hash in the payload** and re-embed only rows whose text changed; embedding calls cost money.
- **Deletes:** CDC delete events must become `points/delete`, or deleted rows keep showing up in search.
- **Chunking (RAG):** split documents into ~200–800-token chunks with some overlap; one chunk = one point; payload carries `doc_id`, `chunk_no`, `source_url`, `updated_at` so you can cite and filter.
- **Multi-tenant:** one collection with a `tenant_id` payload field (indexed) is usually better than thousands of small collections (Qdrant Cloud allows 1,000 collections per cluster by default). From v1.11.0 you can mark that field as the tenant key, so Qdrant stores each tenant's points together: `PUT /collections/dishes/index` with `{"field_name": "tenant_id", "field_schema": {"type": "keyword", "is_tenant": true}}`.
- **Spark:** the `qdrant-spark` connector writes a DataFrame of vectors to Qdrant over gRPC: `df.write.format("io.qdrant.spark.Qdrant").option("qdrant_url", "http://<host>:6334").option("collection_name", "dishes").option("schema", df.schema.json()).option("id_field", "item_id").option("vector_fields", "embedding").option("vector_names", "dense").mode("append").save()`. The required options are `qdrant_url` (the gRPC port), `collection_name` and `schema`. Set `id_field`, or every row gets a random UUID and re-runs duplicate points. `vector_fields` (DataFrame columns) and `vector_names` (the collection's named vectors) replace the older `embedding_field` and `vector_name`, which the README marks deprecated. Other options: `batch_size` (default 64), `retries` (default 3) and `api_key`. Maven package: `io.qdrant:spark`. ⚠️ VERIFY the latest connector version, and whether `vector_fields` without `vector_names` writes to an unnamed (default) vector.

---

## 12. SQL → Qdrant cheat sheet
| SQL | Qdrant |
|---|---|
| `CREATE TABLE` | `PUT /collections/<name>` (size + distance) |
| `INSERT … ON CONFLICT DO UPDATE` | `PUT /collections/<name>/points` (upsert by id) |
| `SELECT * WHERE id = 4` | `GET /collections/<name>/points/4` |
| `SELECT … WHERE … LIMIT 10 OFFSET …` | `POST …/points/scroll` with `filter` and `offset` |
| `ORDER BY embedding <=> :q LIMIT 5` (pgvector) | `POST …/points/query` with `"query": [...]`, `"limit": 5` |
| `WHERE veg AND price <= 300` | `"filter": {"must": [...]}` |
| `UPDATE … SET price = 95` | `POST …/points/payload` |
| `DELETE … WHERE` | `POST …/points/delete` with `points` or `filter` |
| `CREATE INDEX` on a column | `PUT …/index` (payload index) |
| `SELECT COUNT(*)` | `POST …/points/count` |

---

## Interview questions
1. What are a collection, a point, a vector and a payload?
2. Why is vector search *approximate*? What is HNSW, and which knobs trade speed for recall? *(`m`, `ef_construct`, `hnsw_ef`; measure with `exact: true`.)*
3. Cosine vs dot product vs Euclidean: when does the choice matter? *(For normalised vectors cosine and dot give the same ranking; use what the embedding model recommends.)*
4. Filtering before vs after the vector search: what goes wrong with "search top 10, then filter"? *(You can end up with fewer than 10, or zero, results.)*
5. How do you keep a vector index in sync with a source table? *(Stable ids, upserts, content hash, CDC deletes, aliases for full rebuilds.)*
6. Qdrant vs pgvector: how do you choose?
7. How would you cut memory for 50 million 1,536-dim vectors? *(Quantization + `on_disk` + rescoring; maybe a smaller embedding size.)*
8. What is hybrid search and why is it needed for RAG?

## Gotchas
- **Ids must be unsigned integers or UUIDs.** A string like `"dish-4"` is rejected; hash it into a UUID
- **Vector size is fixed per collection.** Switching embedding models means a new collection (and re-embedding everything); use an alias so readers don't notice
- **Mixing models:** query vectors from model A against points from model B return nonsense, with no error
- **Forgetting payload indexes:** filtered queries work but slow down sharply as the collection grows
- **No `?wait=true`** in a test: you upsert, query immediately and the point isn't visible yet
- **Score direction:** for `Euclid`/`Manhattan` a *smaller* score is closer; for `Cosine`/`Dot` a *larger* score is closer, so `score_threshold` means different things
- **Treating Qdrant as the source of truth:** keep the original text and ids in your lakehouse so you can rebuild the collection at any time
- Scroll results come in id order, not by relevance; only `query` ranks by similarity
