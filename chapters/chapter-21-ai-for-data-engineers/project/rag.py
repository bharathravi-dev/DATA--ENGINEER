"""RAG building blocks used by the labs and the mini project:
extract -> clean -> sections -> chunks -> embeddings -> vector index -> retrieval (+ filters, BM25, hybrid)
-> grounded prompt -> answer (extractive stand-in for an LLM) -> evaluation.

Embeddings here are computed locally (TF-IDF and LSA) because the lab machine can't download neural embedding
models. The pipeline is the same with a real model: swap the Embedder (see embed_with_bedrock, NOT RUN)."""
import hashlib
import re
from dataclasses import dataclass, field

import numpy as np
from pypdf import PdfReader
from rank_bm25 import BM25Okapi
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

HEADER = re.compile(r"^FoodRun Internal \|.*$")
FOOTER = re.compile(r"^Confidential: \w+\s+Page \d+$")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\+?\d{2}[\s-]?\d{5}[\s-]?\d{5}")


# ---------- extraction and cleaning ----------
def extract_pages(pdf_path):
    return [p.extract_text() or "" for p in PdfReader(str(pdf_path)).pages]


def clean(pages):
    """Drop running headers/footers, re-join lines broken by the layout, fix hyphenation. Returns lines."""
    lines = []
    for page in pages:
        for line in page.splitlines():
            line = line.strip()
            if not line or HEADER.match(line) or FOOTER.match(line):
                continue
            lines.append(line)
    return lines


def is_heading(line, prev):
    words = line.split()
    return (1 <= len(words) <= 4 and line[0].isupper() and not line.endswith((".", ",", ":")) and
            not any(ch.isdigit() for ch in line) and (prev is None or prev.endswith((".", ")")) or prev.startswith("Version")))


def sections(lines):
    """Group lines into (heading, text) using a layout heuristic. Paragraph lines are joined with spaces."""
    title = lines[0] if lines else ""
    out, heading, buf, prev = [], None, [], None
    for i, line in enumerate(lines[1:], 1):
        if line.startswith("Version "):
            prev = line
            continue
        if i == 1 and not line.startswith("Version"):          # title wrapped onto a second line
            title += " " + line
            continue
        if is_heading(line, prev):
            if heading:
                out.append((heading, " ".join(buf)))
            heading, buf = line, []
        else:
            if buf and buf[-1].endswith("-"):
                buf[-1] = buf[-1][:-1] + line
            else:
                buf.append(line)
        prev = line
    if heading:
        out.append((heading, " ".join(buf)))
    return title, out


def scrub_pii(text):
    return PHONE.sub("[PHONE]", EMAIL.sub("[EMAIL]", text))


# ---------- chunking ----------
@dataclass
class Chunk:
    id: str
    doc_id: str
    section: str
    text: str
    meta: dict = field(default_factory=dict)


def chunk_fixed(doc_id, secs, size=300, overlap=50, meta=None):
    """Fixed-size character windows with overlap over the whole document: simple, ignores structure.
    Each chunk records which sections it overlaps (meta['sections']) so it can be evaluated."""
    full, spans = "", []
    for h, text in secs:
        start = len(full)
        full += f"{h}. {text} "
        spans.append((h, start, len(full)))
    out, start, n = [], 0, 0
    while start < len(full):
        end = start + size
        overl = [h for h, a, b in spans if a < end and b > start]
        main = max(spans, key=lambda x: min(end, x[2]) - max(start, x[1]))[0]
        out.append(Chunk(f"{doc_id}#f{n}", doc_id, main, full[start:end], {**(meta or {}), "sections": overl}))
        start += size - overlap
        n += 1
    return out


def chunk_sentences(doc_id, secs, max_sentences=2, meta=None):
    """Sentence windows within sections."""
    out = []
    for h, text in secs:
        sents = re.split(r"(?<=[.!?])\s+", text)
        for i in range(0, len(sents), max_sentences):
            out.append(Chunk(f"{doc_id}#{h}#{i}", doc_id, h, " ".join(sents[i:i + max_sentences]), dict(meta or {})))
    return out


def chunk_sections(doc_id, title, secs, meta=None):
    """One chunk per section, prefixed with the document title and heading (context travels with the chunk)."""
    return [Chunk(f"{doc_id}#{h}", doc_id, h, f"{title}. {h}. {text}", dict(meta or {})) for h, text in secs]


def content_hash(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


# ---------- embeddings ----------
class TfidfEmbedder:
    name = "tfidf"

    def fit(self, texts):
        self.v = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english").fit(texts)
        return self

    def embed(self, texts):
        m = self.v.transform(texts).toarray().astype("float32")
        return m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)


class LsaEmbedder(TfidfEmbedder):
    """Dense vectors from TF-IDF + truncated SVD (latent semantic analysis): a pre-neural 'semantic' embedding."""
    name = "lsa"

    def __init__(self, dims=48):
        self.dims = dims

    def fit(self, texts):
        super().fit(texts)
        self.svd = TruncatedSVD(n_components=min(self.dims, len(texts) - 1), random_state=0).fit(self.v.transform(texts))
        return self

    def embed(self, texts):
        m = self.svd.transform(self.v.transform(texts)).astype("float32")
        return m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)


class HashingEmbedder:
    """Stateless embeddings: hashed word and bigram counts. Unlike TF-IDF/LSA it needs no fitting, so a chunk's
    vector never changes when other documents change: the property that makes incremental indexing possible
    (real embedding models have it too)."""
    name = "hashing"

    def __init__(self, dims=1024):
        from sklearn.feature_extraction.text import HashingVectorizer
        self.v = HashingVectorizer(n_features=dims, ngram_range=(1, 2), alternate_sign=False, stop_words="english",
                                   norm="l2")

    def fit(self, texts):
        return self

    def embed(self, texts):
        return self.v.transform(texts).toarray().astype("float32")


def embed_with_bedrock(texts, model_id="amazon.titan-embed-text-v2:0"):  # pragma: no cover
    """NOT RUN: a real embedding model on Amazon Bedrock (needs AWS credentials and model access)."""
    import json

    import boto3
    br = boto3.client("bedrock-runtime", region_name="ap-south-1")
    out = []
    for t in texts:
        r = br.invoke_model(modelId=model_id, body=json.dumps({"inputText": t, "dimensions": 512}))
        out.append(json.loads(r["body"].read())["embedding"])
    return np.array(out, dtype="float32")


# ---------- retrieval ----------
class Retriever:
    def __init__(self, chunks, embedder, index="faiss"):
        import faiss
        self.chunks, self.embedder = chunks, embedder.fit([c.text for c in chunks])
        vecs = self.embedder.embed([c.text for c in chunks])
        self.index = faiss.IndexFlatIP(vecs.shape[1])          # inner product on normalised vectors = cosine
        self.index.add(vecs)
        self.bm25 = BM25Okapi([tokenize(c.text) for c in chunks])

    def dense(self, q, k=3, allowed=None):
        scores, ids = self.index.search(self.embedder.embed([q]), len(self.chunks))
        hits = [(self.chunks[i], float(s)) for i, s in zip(ids[0], scores[0]) if i >= 0]
        return [h for h in hits if allowed is None or allowed(h[0])][:k]

    def keyword(self, q, k=3, allowed=None):
        scores = self.bm25.get_scores(tokenize(q))
        order = np.argsort(-scores)
        hits = [(self.chunks[i], float(scores[i])) for i in order]
        return [h for h in hits if allowed is None or allowed(h[0])][:k]

    def hybrid(self, q, k=3, allowed=None, rrf_k=60):
        """Reciprocal rank fusion of dense and BM25 rankings."""
        fused = {}
        for ranking in (self.dense(q, len(self.chunks), allowed), self.keyword(q, len(self.chunks), allowed)):
            for rank, (c, _) in enumerate(ranking):
                fused[c.id] = fused.get(c.id, 0) + 1 / (rrf_k + rank + 1)
        by_id = {c.id: c for c in self.chunks}
        return [(by_id[i], s) for i, s in sorted(fused.items(), key=lambda x: -x[1])][:k]


# A domain glossary: how customers and agents talk -> how the documents are written. In production an LLM
# rewrites the query (or generates a hypothetical answer, "HyDE"), or a neural embedding learns these links.
GLOSSARY = {"rider": "delivery partner", "riders": "delivery partners", "money back": "refund", "paid": "payout payouts",
            "licences": "documents licence", "licenses": "documents licence", "deleting": "erasure", "deadline": "completed within",
            "kitchen": "restaurant", "drop": "delivery", "charge": "commission", "real phone": "unmasked phone"}


def expand_query(q):
    low = q.lower()
    return q + " " + " ".join(v for k, v in GLOSSARY.items() if re.search(rf"\b{re.escape(k)}\b", low))


def tokenize(text):
    return re.findall(r"[a-z0-9]+", text.lower())


# ---------- generation ----------
PROMPT = """You are FoodRun's support assistant. Answer the question using ONLY the context below.
If the context does not contain the answer, say "I don't know based on the policy documents."
Cite the sources you used as [doc_id#section].

Context:
{context}

Question: {question}
Answer:"""


def build_prompt(question, hits):
    ctx = "\n\n".join(f"[{c.doc_id}#{c.section}] {c.text}" for c, _ in hits)
    return PROMPT.format(context=ctx, question=question)


def _norm(words):
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words} - STOP


def extractive_answer(question, hits, min_overlap=2):
    """Stand-in for the LLM: return the context sentence that best matches the (expanded) question, with its
    citation. Sentences are scored by word overlap with the question plus the chunk's heading words, a small
    bonus for higher-ranked chunks, and a bonus for sentences with a number when the question asks for a quantity. It can't paraphrase or combine facts, which is what an LLM adds, and it never
    invents anything."""
    q = _norm(tokenize(expand_query(question)))
    wants_quantity = bool(re.match(r"(how (long|much|many|fast)|when|by when|what time|what hours|which day|what percentage|what fee)",
                                   question.lower()))
    best, cite, best_score = None, None, 0
    for rank, (c, _) in enumerate(hits):
        head = _norm(tokenize(c.section))
        body = c.text.split(". ", 2)[-1] if c.text.count(". ") >= 2 else c.text
        for s in re.split(r"(?<=[.!?])\s+", body):
            words = _norm(tokenize(s))
            score = len(q & words) + 0.5 * len(q & head) - 0.1 * rank
            if wants_quantity and re.search(r"\d|monday|tuesday|wednesday|thursday|friday|saturday|sunday", s.lower()):
                score += 1                                    # answer-type hint: quantity questions want a number
            if score > best_score:
                best, cite, best_score = s, f"{c.doc_id}#{c.section}", score
    if best_score < min_overlap:
        return "I don't know based on the policy documents.", None
    return f"{best} [{cite}]", cite


STOP = {"the", "a", "an", "is", "are", "do", "does", "what", "how", "when", "who", "to", "of", "for", "my", "i", "if",
        "can", "be", "in", "on", "we", "our", "must", "long", "much", "should", "which"}


def generate_with_llm(prompt, model_id="anthropic.claude-sonnet-4-5"):  # pragma: no cover
    """NOT RUN: call a chat model through Amazon Bedrock's Converse API (needs credentials and model access).
    ⚠️ VERIFY the model id available in your account/region."""
    import boto3
    br = boto3.client("bedrock-runtime", region_name="ap-south-1")
    r = br.converse(modelId=model_id, messages=[{"role": "user", "content": [{"text": prompt}]}],
                    inferenceConfig={"maxTokens": 300, "temperature": 0})
    return r["output"]["message"]["content"][0]["text"]


# ---------- evaluation ----------
def evaluate(retrieve, golden, k=3):
    """recall@k: a chunk from the right document containing the answer phrase is in the top k; plus MRR."""
    hits_at_k, rr, misses = 0, 0.0, []
    for q, doc, _sec, phrase in golden:
        res = retrieve(q, k=10)
        ranks = [i for i, (c, _) in enumerate(res) if c.doc_id == doc and phrase in c.text]
        if ranks and ranks[0] < k:
            hits_at_k += 1
        else:
            misses.append(q)
        rr += 1 / (ranks[0] + 1) if ranks else 0
    return {"recall@k": hits_at_k / len(golden), "mrr": rr / len(golden), "misses": misses}
