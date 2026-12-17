"""Lab 02: preparing unstructured data for AI: extract text from PDFs, remove layout noise, recover structure,
handle tables, scrub PII, drop superseded versions, attach metadata, and write chunks as JSONL."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import corpus  # noqa: E402
import rag  # noqa: E402
from common import WORK, ensure_pdfs, title  # noqa: E402

pdfs = ensure_pdfs()

title("1. raw extraction: what pypdf gives you")
raw = rag.extract_pages(WORK / "pdfs" / "delivery-sop.pdf")
print(f"  delivery-sop.pdf: {len(raw)} pages. Start of page 2, raw:")
for line in raw[1].splitlines()[:6]:
    print(f"    | {line}")
print("  Running header and footer land in the middle of the text; every visual line ends with a line break.")

title("2. clean: drop headers/footers, rebuild paragraphs and sections")
total_lines = removed = 0
for p in pdfs:
    pages = rag.extract_pages(p)
    n = sum(len(pg.splitlines()) for pg in pages)
    total_lines += n
    removed += n - len(rag.clean(pages))
print(f"  {len(pdfs)} PDFs, {total_lines} raw lines, {removed} header/footer lines removed")
truth = {d["id"]: [h for h, _ in d["sections"]] for d in corpus.DOCS}
docs, ok = {}, 0
for p in pdfs:
    t, secs = rag.sections(rag.clean(rag.extract_pages(p)))
    docs[p.stem] = (t, secs)
    found = [h for h, _ in secs if h != "Commission table"]
    ok += found == truth[p.stem]
print(f"  section headings recovered exactly in {ok} of {len(pdfs)} documents (checked against the source text)")
sop = dict(docs["delivery-sop"][1])
print(f"  'Cash on delivery' paragraph, rebuilt across the page break:\n    {sop['Cash on delivery']}")
print("  Always measure your parser against a few documents you know; layout heuristics break silently.")

title("3. tables lose their structure in plain text")
print(f"  onboarding 'Commission table' as extracted: {dict(docs['restaurant-onboarding'][1])['Commission table']!r}")
print("  Fix: extract tables separately (pdfplumber, Camelot, AWS Textract, Azure Document Intelligence,")
print("  Databricks ai_parse_document) and store them as Markdown rows, e.g. '| New | 12% | first 90 days |'.")

title("4. scrub PII before it reaches an index or a model")
esc = dict(docs["finance-close"][1])["Escalation"]
print(f"  before: {esc}")
print(f"  after:  {rag.scrub_pii(esc)}")
print("  Names need NER (spaCy, Presidio, Comprehend, Azure AI Language) or a lookup; regexes catch emails/phones.")

title("5. versions: keep only the current one")
meta = {d["id"]: d for d in corpus.DOCS}
current = [i for i in docs if "superseded" not in meta[i]["version"]]
print(f"  {len(docs)} files, 'Customer Refund Policy' appears twice; v1 is marked superseded -> indexing {len(current)}")
print("  Indexing both is a classic RAG bug: v1 says 24 hours, v2 says 48, and the model may quote either.")

title("6. chunks with metadata, as JSONL (the hand-off to the embedding job)")
out = WORK / "chunks.jsonl"
rows = []
for doc_id in current:
    t, secs = docs[doc_id]
    for c in rag.chunk_sections(doc_id, t, [(h, rag.scrub_pii(x)) for h, x in secs],
                                meta={"audience": meta[doc_id]["audience"], "version": meta[doc_id]["version"],
                                      "source": f"pdfs/{doc_id}.pdf"}):
        rows.append({"id": c.id, "doc_id": c.doc_id, "section": c.section, "text": c.text,
                     "hash": rag.content_hash(c.text), **c.meta})
out.write_text("\n".join(json.dumps(r) for r in rows))
print(f"  {len(rows)} chunks -> work/chunks.jsonl; one example:")
print("  " + json.dumps(rows[0])[:300] + " ...")
print("  The content hash lets the next run re-embed only changed chunks (mini project).")
