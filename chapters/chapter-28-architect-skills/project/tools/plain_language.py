"""Plain-language check (lesson 04): is this paragraph readable by a non-technical stakeholder?

Flesch reading ease (higher is easier; 60+ is plain English), average sentence length, and a jargon list
with plain alternatives. The syllable counter is a heuristic: good enough to compare two drafts.
"""
import re

JARGON = {
    "idempotent": "safe to re-run",
    "idempotency": "safe re-runs",
    "cdc": "copying changes from the app database as they happen",
    "change data capture": "copying changes from the app database as they happen",
    "kafka": "an event pipeline",
    "lakehouse": "the central data store",
    "medallion": "raw, cleaned and business-ready layers",
    "p95": "95 times out of 100",
    "sla": "the promise we make",
    "slo": "our internal target",
    "latency": "delay",
    "throughput": "volume per second",
    "schema evolution": "adding fields without breaking reports",
    "partitioning": "organising the data by date",
    "orchestration": "scheduling",
    "backfill": "reprocessing past data",
    "egress": "data transfer fees",
    "micro-batch": "small batches every minute",
    "spark": "the processing engine",
    "delta": "the table format",
    "upsert": "update or insert",
    "merge": "update",
    "dag": "the job schedule",
}


def syllables(word):
    w = word.lower()
    groups = re.findall(r"[aeiouy]+", w)
    n = len(groups)
    if w.endswith("e") and n > 1 and not w.endswith(("le", "ee")):
        n -= 1
    return max(n, 1)


def stats(text):
    sentences = [s for s in re.split(r"[.!?]+\s", text.strip()) if s.strip()]
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", text)
    syl = sum(syllables(w) for w in words)
    wps = len(words) / max(len(sentences), 1)
    flesch = 206.835 - 1.015 * wps - 84.6 * (syl / max(len(words), 1))
    jargon = sorted({j for j in JARGON if re.search(rf"\b{re.escape(j)}\b", text.lower())})
    return dict(words=len(words), sentences=len(sentences), words_per_sentence=round(wps, 1),
                flesch=round(flesch, 1), jargon=jargon)
