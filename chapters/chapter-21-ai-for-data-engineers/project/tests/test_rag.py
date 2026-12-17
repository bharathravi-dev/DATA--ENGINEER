"""Tests for the Chapter 21 RAG pipeline pieces. Run: pytest -q tests (from project/)."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import corpus  # noqa: E402
import rag  # noqa: E402
import stores  # noqa: E402


@pytest.fixture(scope="module")
def docs(tmp_path_factory):
    out = tmp_path_factory.mktemp("pdfs")
    meta = {d["id"]: {"audience": d["audience"], "version": d["version"]} for d in corpus.DOCS}
    res = {}
    for p in corpus.make_pdfs(out):
        t, secs = rag.sections(rag.clean(rag.extract_pages(p)))
        res[p.stem] = (t, secs, meta[p.stem])
    return res


def section_chunks(docs, drop_superseded=True):
    return [c for i, (t, s, m) in docs.items() if not (drop_superseded and "superseded" in m["version"])
            for c in rag.chunk_sections(i, t, s, m)]


def test_pdf_round_trip_recovers_every_section(docs):
    """Headers, footers and page numbers are removed and every section comes back word for word."""
    for d in corpus.DOCS:
        title, secs = docs[d["id"]][0], docs[d["id"]][1]
        assert title == d["title"]
        extra = [h for h, _ in secs if h == "Commission table"]          # the PDF-only table (lab 02 flattens it)
        assert [x for x in secs if x[0] not in extra] == d["sections"], d["id"]


def test_scrub_pii_masks_email_and_phone():
    s = rag.scrub_pii("Call Priya on +91 98765 43210 or mail priya.menon@foodrun.example today.")
    assert "[PHONE]" in s and "[EMAIL]" in s and "98765" not in s and "@" not in s


def test_fixed_chunks_cover_the_text_with_overlap():
    secs = [("A", "x" * 250), ("B", "y" * 250)]
    ch = rag.chunk_fixed("d", secs, size=100, overlap=20)
    assert all(len(c.text) <= 100 for c in ch)
    assert ch[0].text[-20:] == ch[1].text[:20]                      # the overlap repeats
    assert "".join(c.text[:80] for c in ch[:-1]) + ch[-1].text == "A. " + "x" * 250 + " B. " + "y" * 250 + " "
    assert any(set(c.meta["sections"]) == {"A", "B"} for c in ch)   # a chunk can straddle two sections


def test_hybrid_with_glossary_meets_the_quality_gate(docs):
    r = rag.Retriever(section_chunks(docs), rag.TfidfEmbedder())
    res = rag.evaluate(lambda q, k: r.hybrid(rag.expand_query(q), k), corpus.GOLDEN, k=3)
    assert res["recall@k"] >= 0.85, res["misses"]


def test_unanswerable_questions_get_i_dont_know(docs):
    r = rag.Retriever(section_chunks(docs), rag.TfidfEmbedder())
    for q in corpus.UNANSWERABLE:
        ans, cite = rag.extractive_answer(q, r.hybrid(rag.expand_query(q), 3))
        assert cite is None and ans.startswith("I don't know"), (q, ans)


def test_audience_filter_never_leaks(docs):
    """Access control lives in the retrieval query: a public caller never gets internal or restricted chunks."""
    emb = rag.HashingEmbedder(1024)
    st = stores.MemoryStore(1024)
    ch = section_chunks(docs)
    st.begin_staging()
    st.upsert(ch, emb.embed([c.text for c in ch]))
    st.publish()
    for q, *_ in corpus.GOLDEN:
        eq = rag.expand_query(q)
        for c, _ in st.search(eq, emb.embed([eq])[0], 5, ("public",)):
            assert c.meta["audience"] == "public", (q, c.id)


def test_staging_is_invisible_until_publish(docs):
    emb = rag.HashingEmbedder(1024)
    st = stores.MemoryStore(1024)
    ch = section_chunks(docs)
    st.begin_staging()
    st.upsert(ch, emb.embed([c.text for c in ch]))
    assert st.count() == 0 and st.count("chunks_staging") == len(ch)
    st.publish()
    assert st.count() == len(ch)
    st.begin_staging()
    st.delete([ch[0].id])
    assert st.count() == len(ch)                                     # readers still see the full index
    q = emb.embed([ch[0].text])[0]
    assert st.search(ch[0].text, q, 1, ("public", "internal", "restricted"))[0][0].id == ch[0].id


def test_content_hash_drives_incremental_reembedding():
    a = rag.Chunk("d#A", "d", "A", "Refunds within 48 hours.")
    b = rag.Chunk("d#A", "d", "A", "Refunds within 72 hours.")
    assert rag.content_hash(a.text) == rag.content_hash("Refunds within 48 hours.")
    assert rag.content_hash(a.text) != rag.content_hash(b.text)
    v = rag.HashingEmbedder(1024).embed([a.text, a.text])
    assert np.allclose(v[0], v[1]) and abs(np.linalg.norm(v[0]) - 1) < 1e-6   # stateless and normalised
