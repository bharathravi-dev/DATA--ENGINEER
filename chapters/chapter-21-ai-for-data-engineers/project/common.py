"""Shared paths and helpers for Chapter 21."""
from pathlib import Path

import corpus
import rag

HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
PDFS = WORK / "pdfs"


def ensure_pdfs():
    if not (PDFS / "finance-close.pdf").exists():
        corpus.make_pdfs(PDFS)
    return sorted(PDFS.glob("*.pdf"))


def load_docs():
    """Extract, clean and section every PDF. Returns {doc_id: (title, sections, meta)}."""
    out = {}
    meta = {d["id"]: {"audience": d["audience"], "version": d["version"]} for d in corpus.DOCS}
    for p in ensure_pdfs():
        title, secs = rag.sections(rag.clean(rag.extract_pages(p)))
        out[p.stem] = (title, secs, meta[p.stem])
    return out


def title(s):
    print(f"\n== {s} ==")
