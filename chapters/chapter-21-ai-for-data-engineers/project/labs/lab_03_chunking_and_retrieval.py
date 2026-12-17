"""Lab 03: how chunking, the embedding and the retrieval method change retrieval quality, measured with
recall@3 and MRR on 20 golden questions."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import corpus  # noqa: E402
import rag  # noqa: E402
from common import load_docs, title  # noqa: E402

docs = {k: v for k, v in load_docs().items() if "superseded" not in v[2]["version"]}
strategies = {
    "fixed 300 chars, 50 overlap": lambda: [c for i, (t, s, m) in docs.items() for c in rag.chunk_fixed(i, s, 300, 50, m)],
    "fixed 120 chars, 20 overlap": lambda: [c for i, (t, s, m) in docs.items() for c in rag.chunk_fixed(i, s, 120, 20, m)],
    "2-sentence windows": lambda: [c for i, (t, s, m) in docs.items() for c in rag.chunk_sentences(i, s, 2, m)],
    "section + title prefix": lambda: [c for i, (t, s, m) in docs.items() for c in rag.chunk_sections(i, t, s, m)],
}

title("1. chunk counts")
for name, make in strategies.items():
    ch = make()
    print(f"  {name:28s} {len(ch):3d} chunks, average {sum(len(c.text) for c in ch) / len(ch):4.0f} chars")

title("2. recall@3 / MRR for each chunking x retrieval method (20 golden questions)")
print(f"  {'chunking':28s} {'tfidf dense':>14s} {'lsa dense':>14s} {'bm25':>14s} {'hybrid (rrf)':>14s}")
best = None
for name, make in strategies.items():
    ch = make()
    tf, lsa = rag.Retriever(ch, rag.TfidfEmbedder()), rag.Retriever(ch, rag.LsaEmbedder(48))
    cells = []
    for fn in (tf.dense, lsa.dense, tf.keyword, tf.hybrid):
        r = rag.evaluate(fn, corpus.GOLDEN, k=3)
        cells.append(f"{r['recall@k']:.2f} / {r['mrr']:.2f}")
        if best is None or r["recall@k"] > best[0]:
            best = (r["recall@k"], name, fn.__name__, r["misses"])
    print(f"  {name:28s} " + " ".join(f"{c:>14s}" for c in cells))

title("3. add query rewriting with a domain glossary (section chunks)")
ch = strategies["section + title prefix"]()
tf, lsa = rag.Retriever(ch, rag.TfidfEmbedder()), rag.Retriever(ch, rag.LsaEmbedder(48))
print(f"  example: {rag.expand_query('How much cash can a rider hold?')!r}")
for label, fn in [("tfidf dense", tf.dense), ("lsa dense", lsa.dense), ("bm25", tf.keyword), ("hybrid (rrf)", tf.hybrid)]:
    r = rag.evaluate(lambda q, k, fn=fn: fn(rag.expand_query(q), k), corpus.GOLDEN, k=3)
    print(f"  {label:14s} recall@3 {r['recall@k']:.2f}  MRR {r['mrr']:.2f}  misses {len(r['misses'])}")
    if r["recall@k"] >= best[0]:
        best = (r["recall@k"], "section + title prefix + query rewriting", label, r["misses"])

print("  Caution: the glossary was written after looking at these misses, so 1.00 is optimistic (tuned on the")
print("  test set). Keep a held-out set of questions you never tune on; exercise 9 asks you to write one.")

title("4. what still fails")
print(f"  best: {best[1]} with {best[2]}: recall@3 {best[0]:.2f}")
for q in best[3]:
    print(f"    miss: {q}")
print("""  Questions use customers' words ('rider', 'money back', 'paid'); documents use policy words ('delivery partner',
  'refund', 'payout'). Lexical methods can't bridge that; query rewriting or neural embeddings can.
  Section chunks with the title and heading prefixed keep each answer whole and carry context words (the
  'contextual chunk header' trick). Small fixed chunks cut answers in half. Evaluate on your own golden set:
  there is no universally best chunk size or retriever.""")
