"""Lab 04: vector indexes and databases: FAISS exact vs approximate (IVF, HNSW) on 50k vectors, then pgvector in
Postgres (Docker) with an HNSW index and a metadata filter."""
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import faiss  # noqa: E402
import numpy as np  # noqa: E402

import rag  # noqa: E402
from common import load_docs, title  # noqa: E402

title("1. FAISS: exact search vs approximate nearest neighbour (ANN) on 50,000 x 128 vectors")
rng = np.random.default_rng(21)
centers = rng.normal(size=(200, 128)).astype("float32")
base = (centers[rng.integers(0, 200, 50_000)] + 0.35 * rng.normal(size=(50_000, 128))).astype("float32")
queries = (centers[rng.integers(0, 200, 1_000)] + 0.35 * rng.normal(size=(1_000, 128))).astype("float32")
faiss.normalize_L2(base)
faiss.normalize_L2(queries)

flat = faiss.IndexFlatIP(128)
flat.add(base)
t0 = time.perf_counter()
_, truth = flat.search(queries, 10)
flat_ms = (time.perf_counter() - t0) * 1000 / len(queries)


def bench(name, index, train=False, **params):
    t0 = time.perf_counter()
    if train:
        index.train(base)
    index.add(base)
    build = time.perf_counter() - t0
    for k, v in params.items():
        for val in v:
            if k == "nprobe":
                index.nprobe = val
            else:
                index.hnsw.efSearch = val
            t0 = time.perf_counter()
            _, ids = index.search(queries, 10)
            ms = (time.perf_counter() - t0) * 1000 / len(queries)
            recall = np.mean([len(set(a) & set(b)) / 10 for a, b in zip(ids, truth)])
            print(f"  {name:16s} {k + '=' + str(val):13s} build {build:5.2f}s  query {ms:6.3f} ms  recall@10 {recall:.3f}")


print(f"  {'Flat (exact)':16s} {'':13s} build  0.00s  query {flat_ms:6.3f} ms  recall@10 1.000")
bench("IVF (256 lists)", faiss.IndexIVFFlat(faiss.IndexFlatIP(128), 128, 256, faiss.METRIC_INNER_PRODUCT), train=True, nprobe=[1, 8, 32])
bench("HNSW (M=32)", faiss.IndexHNSWFlat(128, 32, faiss.METRIC_INNER_PRODUCT), efSearch=[16, 64, 256])
print("  ANN trades a little recall for speed: tune nprobe / efSearch against your recall target.")
print("  Under ~100k vectors, exact search is often fast enough and simplest. Product quantization (IVFPQ)")
print("  compresses vectors when memory is the limit.")

title("2. pgvector: vectors inside Postgres, next to your metadata")
docs = {k: v for k, v in load_docs().items() if "superseded" not in v[2]["version"]}
chunks = [c for i, (t, s, m) in docs.items() for c in rag.chunk_sections(i, t, [(h, rag.scrub_pii(x)) for h, x in s], m)]
emb = rag.LsaEmbedder(48).fit([c.text for c in chunks])
vecs = emb.embed([c.text for c in chunks])
name = "ch21-pgvector"
subprocess.run(["docker", "rm", "-f", name], capture_output=True)
subprocess.run(["docker", "run", "-d", "--name", name, "-e", "POSTGRES_PASSWORD=lab-only", "-p", "127.0.0.1:55433:5432",
                "pgvector/pgvector:pg17"], check=True, capture_output=True)
try:
    import psycopg
    from pgvector.psycopg import register_vector
    for _ in range(60):
        try:
            conn = psycopg.connect("postgresql://postgres:lab-only@127.0.0.1:55433/postgres", autocommit=True)
            break
        except psycopg.OperationalError:
            time.sleep(0.5)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)
    print("  $ CREATE EXTENSION vector;  pgvector", conn.execute("SELECT extversion FROM pg_extension WHERE extname='vector'").fetchone()[0])
    conn.execute(f"""CREATE TABLE chunks (id text PRIMARY KEY, doc_id text, section text, audience text, text text,
                                          embedding vector({vecs.shape[1]}))""")
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO chunks VALUES (%s, %s, %s, %s, %s, %s)",
                        [(c.id, c.doc_id, c.section, c.meta["audience"], c.text, v) for c, v in zip(chunks, vecs)])
    conn.execute("CREATE INDEX ON chunks USING hnsw (embedding vector_cosine_ops)")
    print(f"  inserted {len(chunks)} chunks; created an HNSW index with vector_cosine_ops")
    q = "By when must the revenue numbers be final at month end?"
    qv = emb.embed([q])[0]
    sql = """SELECT doc_id, section, audience, round((1 - (embedding <=> %s))::numeric, 3)::float AS cosine
             FROM chunks WHERE audience = ANY(%s) ORDER BY embedding <=> %s LIMIT 3"""
    for aud in (["public"], ["public", "internal", "restricted"]):
        rows = conn.execute(sql, (qv, aud, qv)).fetchall()
        print(f"  audience {aud}:")
        for r in rows:
            print(f"      {r}")
    conn.execute("SET enable_seqscan = off")
    plan = [r[0] for r in conn.execute("EXPLAIN " + sql.replace("%s", "%s"), (qv, ["public"], qv)).fetchall()]
    print("  plan: " + " | ".join(p.strip() for p in plan if "Index" in p or "Limit" in p)[:160])
    print("  A support bot for customers queries with audience ['public'] and never sees the finance runbook.")
    print("  <=> is cosine distance (<-> L2, <#> negative inner product). The filter and the vector search run in")
    print("  one SQL query, with transactions, joins and backups you already have: pgvector's main selling point.")
finally:
    subprocess.run(["docker", "rm", "-f", name], capture_output=True)
    print("  (container removed)")
