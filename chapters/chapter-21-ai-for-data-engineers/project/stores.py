"""Vector stores for the mini project: Postgres + pgvector (vector search and full-text search in one database)
and an in-memory FAISS + BM25 fallback when Docker isn't available. Both support staging + atomic publish."""
import subprocess
import time

import numpy as np

import rag

PG_NAME, PG_PORT = "ch21-mini-pgvector", 55434


def rrf(*rankings, k=60):
    fused = {}
    for ranking in rankings:
        for rank, cid in enumerate(ranking):
            fused[cid] = fused.get(cid, 0) + 1 / (k + rank + 1)
    return [cid for cid, _ in sorted(fused.items(), key=lambda x: -x[1])]


class PgStore:
    kind = "pgvector"

    def __init__(self, dims):
        import psycopg
        from pgvector.psycopg import register_vector
        subprocess.run(["docker", "rm", "-f", PG_NAME], capture_output=True)
        subprocess.run(["docker", "run", "-d", "--name", PG_NAME, "-e", "POSTGRES_PASSWORD=lab-only", "-p",
                        f"127.0.0.1:{PG_PORT}:5432", "pgvector/pgvector:pg17"], check=True, capture_output=True)
        for _ in range(80):
            try:
                self.c = psycopg.connect(f"postgresql://postgres:lab-only@127.0.0.1:{PG_PORT}/postgres", autocommit=True)
                break
            except psycopg.OperationalError:
                time.sleep(0.5)
        self.c.execute("CREATE EXTENSION IF NOT EXISTS vector")
        register_vector(self.c)
        for t in ("chunks", "chunks_staging"):
            self.c.execute(f"""CREATE TABLE {t} (id text PRIMARY KEY, doc_id text, section text, audience text,
                               version text, text text, hash text, embedding vector({dims}))""")

    def begin_staging(self):
        self.c.execute("TRUNCATE chunks_staging; INSERT INTO chunks_staging SELECT * FROM chunks")

    def hashes(self, table="chunks_staging"):
        return dict(self.c.execute(f"SELECT id, hash FROM {table}").fetchall())

    def upsert(self, rows, vecs):
        with self.c.cursor() as cur:
            cur.executemany("""INSERT INTO chunks_staging VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                               ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, hash = EXCLUDED.hash,
                               version = EXCLUDED.version, audience = EXCLUDED.audience, embedding = EXCLUDED.embedding""",
                            [(r.id, r.doc_id, r.section, r.meta["audience"], r.meta["version"], r.text, r.meta["hash"], v)
                             for r, v in zip(rows, vecs)])

    def delete(self, ids):
        if ids:
            self.c.execute("DELETE FROM chunks_staging WHERE id = ANY(%s)", (list(ids),))

    def publish(self):
        """Build the ANN index on staging first, then swap staging into production in one transaction:
        readers see the old index or the new one, never half of it, and never a table without its index."""
        self.c.execute("DROP INDEX IF EXISTS chunks_staging_hnsw")
        self.c.execute("CREATE INDEX chunks_staging_hnsw ON chunks_staging USING hnsw (embedding vector_cosine_ops)")
        with self.c.transaction():
            self.c.execute("ALTER TABLE chunks RENAME TO chunks_old")
            self.c.execute("ALTER TABLE chunks_staging RENAME TO chunks")
            self.c.execute("ALTER TABLE chunks_old RENAME TO chunks_staging")
            self.c.execute("ALTER INDEX IF EXISTS chunks_hnsw RENAME TO chunks_hnsw_old")
            self.c.execute("ALTER INDEX chunks_staging_hnsw RENAME TO chunks_hnsw")
            self.c.execute("ALTER INDEX IF EXISTS chunks_hnsw_old RENAME TO chunks_staging_hnsw")

    def search(self, qtext, qvec, k, audiences, table="chunks"):
        dense = [r[0] for r in self.c.execute(
            f"SELECT id FROM {table} WHERE audience = ANY(%s) ORDER BY embedding <=> %s, id LIMIT 10", (list(audiences), qvec))]
        terms = " | ".join(sorted(set(rag.tokenize(qtext)) - rag.STOP)) or "x"
        kw = [r[0] for r in self.c.execute(
            f"""SELECT id FROM {table}, to_tsquery('english', %s) q WHERE audience = ANY(%s) AND to_tsvector('english', text) @@ q
                ORDER BY ts_rank_cd(to_tsvector('english', text), q) DESC, id LIMIT 10""", (terms, list(audiences)))]
        ids = rrf(dense, kw)[:k]
        rows = {r[0]: r for r in self.c.execute(
            f"SELECT id, doc_id, section, audience, version, text, 1 - (embedding <=> %s) FROM {table} WHERE id = ANY(%s)", (qvec, ids))}
        return [(rag.Chunk(i, rows[i][1], rows[i][2], rows[i][5], {"audience": rows[i][3], "version": rows[i][4]}), float(rows[i][6]))
                for i in ids if i in rows]

    def count(self, table="chunks"):
        return self.c.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

    def close(self):
        subprocess.run(["docker", "rm", "-f", PG_NAME], capture_output=True)


class MemoryStore:
    """FAISS-free fallback: exact cosine search with numpy + BM25, same interface."""
    kind = "memory (numpy + BM25)"

    def __init__(self, dims):
        self.live, self.staging = {}, {}

    def begin_staging(self):
        self.staging = dict(self.live)

    def hashes(self, table="chunks_staging"):
        src = self.staging if table == "chunks_staging" else self.live
        return {i: r[0].meta["hash"] for i, r in src.items()}

    def upsert(self, rows, vecs):
        for r, v in zip(rows, vecs):
            self.staging[r.id] = (r, v)

    def delete(self, ids):
        for i in ids:
            self.staging.pop(i, None)

    def publish(self):
        self.live, self.staging = self.staging, dict(self.staging)

    def search(self, qtext, qvec, k, audiences, table="chunks"):
        from rank_bm25 import BM25Okapi
        src = self.staging if table == "chunks_staging" else self.live
        items = [(i, r, v) for i, (r, v) in src.items() if r.meta["audience"] in audiences]
        if not items:
            return []
        dense = [items[j][0] for j in np.argsort(-np.array([v @ qvec for _, _, v in items]))[:10]]
        bm = BM25Okapi([rag.tokenize(r.text) for _, r, _ in items]).get_scores(rag.tokenize(qtext))
        kw = [items[j][0] for j in np.argsort(-bm)[:10] if bm[j] > 0]
        return [(src[i][0], float(src[i][1] @ qvec)) for i in rrf(dense, kw)[:k]]

    def count(self, table="chunks"):
        return len(self.live if table == "chunks" else self.staging)

    def close(self):
        pass
