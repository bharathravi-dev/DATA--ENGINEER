# pgvector Commands (vector search inside PostgreSQL)

> **What it is:** a PostgreSQL **extension** that adds a `VECTOR(n)` column type, distance operators and two approximate-nearest-neighbour index types (HNSW and IVFFlat). Your embeddings sit in the same table as your normal columns, so one SQL query can do "closest 5 dishes to this question, veg only, from restaurants open now" with joins, transactions and backups you already know.
> **As a data engineer** you'll add an `embedding` column, backfill it from an embedding model, keep it fresh when rows change, and pick and tune the index.
> **Managed:** available on most hosted PostgreSQL: AWS RDS / Aurora, Google Cloud SQL / AlloyDB, Azure Database for PostgreSQL, Supabase, Neon (the README keeps a provider list at https://github.com/pgvector/pgvector/issues/54). Check the version your provider ships with `SELECT extversion FROM pg_extension WHERE extname = 'vector';`: HNSW needs 0.5.0+, `halfvec`/`bit`/`sparsevec` need 0.7.0+, iterative scans need 0.8.0+. ⚠️ VERIFY your provider's version: it often lags the latest release.
> **Latest release:** pgvector 1.0.0 (2026-12-08). It supports PostgreSQL 15 and newer (13 and 14 were dropped) and turns iterative HNSW scans on by default (see section 6).
> Compare with a dedicated vector database: [Qdrant](../qdrant/01-commands.md).
> Practice data: the same five FoodRun `menu_items` dishes and toy 3-number vectors `[curry, crispy breakfast, sweet]` as lesson 01 and the Qdrant page. Real embeddings have 384–3,072 numbers.
> Official docs: https://github.com/pgvector/pgvector · Last verified: 2026-12-12 against the pgvector README and CHANGELOG (1.0.0), the v0.8.7 README, the pgvector-python README and the Docker Hub tag list. Items still marked ⚠️ VERIFY depend on your provider or version.

---

## 1. The data model
It's just a column:
```
 menu_items
 item_id | item_name        | price | is_veg | embedding
 --------+------------------+-------+--------+----------------
       4 | Masala Dosa      |    90 | true   | [0.1,0.9,0]
      14 | Ghee Roast Dosa  |   120 | true   | [0.2,0.9,0.1]
       3 | Double Ka Meetha |    99 | true   | [0,0.1,0.9]
       8 | Dal Makhani      |   249 | true   | [0.8,0,0.1]
       7 | Butter Chicken   |   349 | false  | [0.9,0,0.1]
```
| Operator | Distance | Smaller = closer? | Index opclass |
|---|---|---|---|
| `<->` | Euclidean (L2) | yes | `vector_l2_ops` |
| `<=>` | Cosine distance (= 1 − cosine similarity) | yes | `vector_cosine_ops` |
| `<#>` | **Negative** inner product | yes | `vector_ip_ops` |
| `<+>` | L1 / Manhattan (0.7.0+) | yes | `vector_l1_ops` |

All operators return a **distance**, so you always `ORDER BY … ASC`. Turn cosine distance into similarity with `1 - (a <=> b)`.

---

## 2. When to use pgvector
| ✅ Good fit | ❌ Poor fit |
|---|---|
| You already run PostgreSQL and have up to a few million vectors | Hundreds of millions of vectors or very high query rates: a dedicated engine (Qdrant, Milvus) scales out more easily |
| You need vector search **plus** joins, transactions and SQL filters in one query | Heavy filtered search where the filter removes most rows (needs care: section 6) |
| You want one system to back up, secure and monitor | You don't want vector index builds competing with your OLTP workload for RAM and CPU |

---

## 3. Running it
```bash
# The pgvector/pgvector image is the official postgres image with the extension already installed
docker run -d --name pgvector -p 5433:5432 -e POSTGRES_PASSWORD=<password> pgvector/pgvector:pg17
psql "postgresql://postgres:<password>@localhost:5433/postgres"
```
Port 5433 on your laptop so it doesn't clash with another PostgreSQL on 5432. Pick the tag for your PostgreSQL major version: `pg15` to `pg19` (Debian trixie, the default since 1.0.0), `pgNN-bookworm`, or a pinned `1.0.0-pgNN`. The README example is `pgvector/pgvector:pg19-trixie`. For big index builds add `--shm-size=1g`: the README says shared memory should be at least `maintenance_work_mem`.

On your own server: `sudo apt install postgresql-17-pgvector` (Debian/Ubuntu, PGDG repo) or `brew install pgvector`.

```sql
CREATE EXTENSION IF NOT EXISTS vector;     -- once per database; the extension is called "vector"
SELECT extversion FROM pg_extension WHERE extname = 'vector';
```

---

## 4. Table, insert, update ⭐
```sql
CREATE TABLE menu_items (
  item_id       INT PRIMARY KEY,
  restaurant_id INT NOT NULL,
  item_name     TEXT NOT NULL,
  category      TEXT,
  price         NUMERIC(8,2) NOT NULL,
  is_veg        BOOLEAN NOT NULL,
  embedding     VECTOR(3)            -- size must match the embedding model (e.g. 384, 1536)
);

INSERT INTO menu_items (item_id, restaurant_id, item_name, category, price, is_veg, embedding) VALUES
  (4,  2, 'Masala Dosa',      'Breakfast', 90,  true,  '[0.1,0.9,0]'),
  (14, 5, 'Ghee Roast Dosa',  'Breakfast', 120, true,  '[0.2,0.9,0.1]'),
  (3,  1, 'Double Ka Meetha', 'Dessert',   99,  true,  '[0,0.1,0.9]'),
  (8,  3, 'Dal Makhani',      'Main',      249, true,  '[0.8,0,0.1]'),
  (7,  3, 'Butter Chicken',   'Main',      349, false, '[0.9,0,0.1]');

-- Adding vectors to an existing table: add the column, then backfill in batches from your pipeline
ALTER TABLE menu_items ADD COLUMN IF NOT EXISTS embedding VECTOR(3);
UPDATE menu_items SET embedding = '[0.1,0.9,0]' WHERE item_id = 4;

-- Re-load safely: upsert by primary key
INSERT INTO menu_items (item_id, restaurant_id, item_name, price, is_veg, embedding)
VALUES (4, 2, 'Masala Dosa', 95, true, '[0.1,0.9,0]')
ON CONFLICT (item_id) DO UPDATE SET price = EXCLUDED.price, embedding = EXCLUDED.embedding;
```
Vectors are written as text `'[1,2,3]'` (cast with `::vector` when the type isn't obvious). Useful functions: `vector_dims(embedding)`, `vector_norm(embedding)`, `l2_normalize(embedding)` (0.7.0+; works on `vector`, `halfvec` and `sparsevec`).

---

## 5. Similarity search ⭐
```sql
-- Top 2 dishes for "crispy South Indian breakfast"
SELECT item_name, ROUND((1 - (embedding <=> '[0.1,0.95,0.05]'))::numeric, 3) AS similarity
FROM   menu_items
ORDER  BY embedding <=> '[0.1,0.95,0.05]'
LIMIT  2;
--  Masala Dosa     | 0.999
--  Ghee Roast Dosa | 0.992

-- With normal SQL filters: veg only, under ₹300, for "rich, creamy curry"
SELECT item_name, price
FROM   menu_items
WHERE  is_veg AND price <= 300
ORDER  BY embedding <=> '[0.95,0.05,0.1]'
LIMIT  2;

-- "More like this dish" (exclude itself)
SELECT m.item_name
FROM   menu_items m, (SELECT embedding FROM menu_items WHERE item_id = 4) q
WHERE  m.item_id <> 4
ORDER  BY m.embedding <=> q.embedding
LIMIT  3;

-- Join to other tables like any column
SELECT r.name AS restaurant, m.item_name
FROM   menu_items m JOIN restaurants r USING (restaurant_id)
ORDER  BY m.embedding <=> '[0.05,0.1,0.95]'
LIMIT  3;
```
For the index to be used, the query must be shaped `ORDER BY <column> <operator> <constant> LIMIT k`, with the **same operator** as the index opclass (`<=>` ↔ `vector_cosine_ops`). Check with `EXPLAIN`.

---

## 6. Indexes: HNSW vs IVFFlat
Without an index every query compares against every row (exact, and fine for a few thousand rows).
```sql
-- HNSW: best default. Good recall/speed; can be built on an empty table; slower build, more memory
CREATE INDEX ON menu_items USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);

-- IVFFlat: faster to build, less memory; build it AFTER loading data (it learns clusters from existing rows)
CREATE INDEX ON menu_items USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
```
| Setting | Index | Default | Higher means |
|---|---|---|---|
| `m` | HNSW (build) | 16 | Better recall, bigger index |
| `ef_construction` | HNSW (build) | 64 | Better recall, slower build |
| `SET hnsw.ef_search = 100;` | HNSW (query) | 40 | Better recall, slower; also the **max rows** the index scan returns |
| `lists` | IVFFlat (build) | — | Rule of thumb: rows/1000 up to 1M rows, √rows above |
| `SET ivfflat.probes = 10;` | IVFFlat (query) | 1.0+: `-1`, meaning √lists (0.8.x and older: 1) | Better recall, slower |

```sql
-- Faster builds
SET maintenance_work_mem = '2GB';                -- the graph should fit in memory while building
SET max_parallel_maintenance_workers = 7;        -- parallel HNSW build (0.6.0+)
CREATE INDEX CONCURRENTLY ON menu_items USING hnsw (embedding vector_cosine_ops);  -- no write lock on a live table

-- Use settings for one transaction only
BEGIN; SET LOCAL hnsw.ef_search = 200; SELECT ...; COMMIT;
```

**Filtering + ANN (the classic trap).** The HNSW scan finds the `ef_search` nearest rows first, *then* PostgreSQL applies your `WHERE`. If only 1% of rows are veg, you may get back fewer rows than `LIMIT`. Fixes:
- a normal B-tree index on the filter column (the planner may then skip the vector index and scan exactly; fine when the filter is selective);
- a **partial index** per common filter: `CREATE INDEX ON menu_items USING hnsw (embedding vector_cosine_ops) WHERE is_veg;`
- raise `hnsw.ef_search`;
- **iterative index scans** (0.8.0+): the index keeps scanning until enough rows pass the filter, up to `hnsw.max_scan_tuples` (20,000 by default) or `ivfflat.max_probes`. `SET hnsw.iterative_scan = strict_order;` keeps exact distance order; `SET hnsw.iterative_scan = relaxed_order;` (or `SET ivfflat.iterative_scan = relaxed_order;`) gives better recall but results may be slightly out of order (wrap the query in a materialized CTE to re-sort). **pgvector 1.0 turns iterative scans on by default for HNSW.** That can slow queries that filter on distance; to switch it off: `ALTER DATABASE dbname SET hnsw.iterative_scan = off;`
- table partitioning by the filter key (e.g. tenant).

---

## 7. Saving space: halfvec, bit, sparsevec
```sql
-- halfvec: 16-bit floats, half the storage, little recall loss (0.7.0+). Up to 4,000 dims indexed vs 2,000 for vector
ALTER TABLE docs ADD COLUMN embedding_half HALFVEC(1536);
CREATE INDEX ON docs USING hnsw (embedding_half halfvec_cosine_ops);

-- Index a half-precision expression of a full vector column (query must use the same cast)
CREATE INDEX ON docs USING hnsw ((embedding::halfvec(1536)) halfvec_cosine_ops);
SELECT id FROM docs ORDER BY embedding::halfvec(1536) <=> '[...]'::halfvec(1536) LIMIT 5;
```
`BIT(n)` supports binary quantization, with `<~>` (Hamming distance) and `<%>` (Jaccard distance), both 0.7.0+. You can index up to 64,000 dimensions with HNSW (`bit_hamming_ops`, `bit_jaccard_ops`) or IVFFlat (`bit_hamming_ops`). `SPARSEVEC` stores sparse (keyword-style) vectors: it holds up to 16,000 non-zero values, but only HNSW indexes it, and only up to 1,000 non-zero values.

---

## 8. Hybrid search (keyword + vector) in plain SQL
Combine PostgreSQL full-text search with vector search using Reciprocal Rank Fusion:
```sql
WITH semantic AS (
  SELECT item_id, RANK() OVER (ORDER BY embedding <=> '[0.1,0.95,0.05]') AS r
  FROM menu_items ORDER BY embedding <=> '[0.1,0.95,0.05]' LIMIT 20
),
keyword AS (
  SELECT item_id, RANK() OVER (ORDER BY ts_rank_cd(to_tsvector('english', item_name), q) DESC) AS r
  FROM menu_items, plainto_tsquery('english', 'dosa') q
  WHERE to_tsvector('english', item_name) @@ q
  LIMIT 20
)
SELECT m.item_name,
       COALESCE(1.0/(60 + s.r), 0) + COALESCE(1.0/(60 + k.r), 0) AS rrf_score
FROM   semantic s FULL JOIN keyword k USING (item_id)
JOIN   menu_items m USING (item_id)
ORDER  BY rrf_score DESC
LIMIT  5;
```

---

## 9. Python: psycopg + pgvector ⭐
```bash
pip install "psycopg[binary]" pgvector numpy
```
```python
import numpy as np
import psycopg
from pgvector.psycopg import register_vector

with psycopg.connect("postgresql://postgres:<password>@localhost:5433/postgres", autocommit=True) as conn:
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)                                  # lets you pass/receive numpy arrays

    q = np.array([0.95, 0.05, 0.1])                         # in real life: model.encode("rich, creamy curry")
    rows = conn.execute(
        """SELECT item_name, 1 - (embedding <=> %s) AS similarity
           FROM menu_items WHERE is_veg
           ORDER BY embedding <=> %s LIMIT 2""",
        (q, q),
    ).fetchall()
    for name, sim in rows:
        print(name, round(sim, 3))

    # Bulk load: COPY is far faster than many INSERTs
    with conn.cursor().copy(
        "COPY menu_items (item_id, restaurant_id, item_name, price, is_veg, embedding) FROM STDIN WITH (FORMAT BINARY)"
    ) as copy:
        copy.set_types(["int4", "int4", "text", "numeric", "bool", "vector"])
        copy.write_row([21, 6, "Paneer Salad", 199, True, np.array([0.3, 0.1, 0.1])])
```
`set_types([... "vector"])` is the documented psycopg 3 binary-COPY form. It needs `register_vector(conn)` first, and you can write rows as numpy arrays or `pgvector.Vector(...)`. Build the vector index **after** the initial load: it is faster. The `pgvector` package also has helpers for SQLAlchemy (`from pgvector.sqlalchemy import VECTOR`, plus `HALFVEC`, `BIT`, `SPARSEVEC`), Django (`from pgvector.django import VectorField`), async psycopg (`register_vector_async`) and asyncpg.

---

## 10. Data-engineering patterns
- **Embed in the pipeline, not in a trigger.** Calling an embedding API inside a transaction is slow and fragile. Mark changed rows (`embedding = NULL` or `embedded_at < updated_at`), then a batch job fills them.
- **Keep the model name with the vectors** (`embedding_model TEXT`), so you know what to re-embed when you switch models.
- **Switching models / dimensions:** add a new column (`embedding_v2 VECTOR(1024)`), backfill, build its index, switch queries, drop the old column.
- **Chunked documents:** a separate `doc_chunks(doc_id, chunk_no, content, embedding)` table, joined back to `documents` for metadata.
- **Index builds are heavy:** run them off-peak, with `CONCURRENTLY`, and watch `pg_stat_progress_create_index`.
- **Reads at scale:** send vector queries to read replicas; the index replicates like any other.

---

## 11. pgvector vs Qdrant
| | pgvector | [Qdrant](../qdrant/01-commands.md) |
|---|---|---|
| What it is | Extension inside PostgreSQL | Separate vector database |
| Query language | SQL (`ORDER BY embedding <=> :q LIMIT 5`) | REST/gRPC JSON, client libraries |
| Joins & transactions | ✅ Yes, with all your other tables | ❌ No; payload only |
| Filtered ANN | Needs care (partial indexes, iterative scans) | Built in (filter applied during HNSW search) |
| Scale-out | Single primary + replicas (or Citus) | Sharding and replication built in |
| Quantization | `halfvec`, `bit` | Scalar, binary, product + rescoring |
| Ops | Nothing new to run | Another service to deploy, secure and back up |
| Sweet spot | ≤ a few million vectors, already on Postgres | Large collections, heavy filtering, vector search as its own service |

---

## 12. SQL cheat sheet
| Task | pgvector |
|---|---|
| Enable | `CREATE EXTENSION vector;` |
| Column | `embedding VECTOR(1536)` |
| Nearest 5 by cosine | `ORDER BY embedding <=> :q LIMIT 5` |
| Cosine similarity value | `1 - (embedding <=> :q)` |
| Nearest by L2 / inner product | `<->` / `<#>` |
| Index | `CREATE INDEX ON t USING hnsw (embedding vector_cosine_ops);` |
| Recall knob (HNSW) | `SET hnsw.ef_search = 100;` |
| Exact search for checking recall | `SET enable_indexscan = off;` (in a test session) |
| Size of the vectors | `vector_dims(embedding)` |

---

## Interview questions
1. What does `ORDER BY embedding <=> :q LIMIT 5` do, and why must you order **ascending**? *(It returns distances; smaller is closer.)*
2. HNSW vs IVFFlat: build time, memory, recall, when each is right. *(HNSW default; IVFFlat needs data loaded first and `probes` tuning.)*
3. Your filtered vector query returns 3 rows even though you asked for 10. Why, and how do you fix it? *(Index scan returns `ef_search` candidates before the WHERE; partial index, higher ef_search, iterative scan.)*
4. Why does the index opclass have to match the operator in the query?
5. How would you add embeddings to a 50-million-row table that's in production? *(Nullable column, batch backfill, `CREATE INDEX CONCURRENTLY`, enough `maintenance_work_mem`, off-peak.)*
6. pgvector or a dedicated vector database? What questions do you ask first? *(Row count, query rate, filter patterns, need for joins/transactions, team's ops capacity.)*
7. How do you measure recall of an ANN index? *(Compare top-k with an exact scan on a sample of queries.)*

## Gotchas
- `CREATE EXTENSION vector`, **not** `pgvector`: the package is pgvector, the extension name is `vector`
- **Wrong operator for the index** (`<->` query on a `vector_cosine_ops` index): no error, just a full scan
- **IVFFlat built on an empty table** has useless clusters; build after loading, and rebuild after big changes
- **`hnsw.ef_search` caps results:** with the default 40, `LIMIT 100` can't return 100 rows from the index
- `VECTOR` columns can be indexed up to **2,000** dimensions; bigger models need `halfvec` (up to 4,000) or a smaller embedding size
- `<#>` is the **negative** inner product, so multiply by −1 to get the actual dot product
- Mixing embeddings from different models in one column gives meaningless distances, with no error
- Index builds eat RAM; if `maintenance_work_mem` is too small, the build is much slower (PostgreSQL shows a notice)
