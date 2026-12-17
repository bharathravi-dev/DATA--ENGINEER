"""Checked solutions for selected Chapter 21 exercises (5, 7, 9, 12, 16, 18). Run: python solutions/solutions.py"""
import re
import sys
from pathlib import Path

import numpy as np
import sqlglot
from sqlglot import exp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import corpus  # noqa: E402
import rag  # noqa: E402
from common import load_docs, title  # noqa: E402


# ---- Exercise 5: extend the PII scrubber to PAN and Aadhaar numbers (Indian ids) ----
PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
AADHAAR = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")


def scrub_more(text):
    return AADHAAR.sub("[AADHAAR]", PAN.sub("[PAN]", rag.scrub_pii(text)))


title("exercise 5: PAN and Aadhaar scrubbing")
s = scrub_more("Owner PAN ABCDE1234F, Aadhaar 1234 5678 9012, phone +91 98450 12345, mail a.b@example.com. Order 1234 ok.")
print(" ", s)
assert "[PAN]" in s and "[AADHAAR]" in s and "[PHONE]" in s and "[EMAIL]" in s and "Order 1234 ok" in s


# ---- Exercise 7: recall@k and MRR by hand ----
def recall_mrr(ranked, relevant, k):
    """ranked: list of lists of ids per question; relevant: the one relevant id per question."""
    hits = sum(1 for r, rel in zip(ranked, relevant) if rel in r[:k])
    rr = sum(1 / (r.index(rel) + 1) for r, rel in zip(ranked, relevant) if rel in r)
    return hits / len(ranked), rr / len(ranked)


title("exercise 7: recall@3 and MRR on a toy example")
ranked = [["a", "b", "c"], ["x", "y", "b"], ["q", "r", "s", "t"], ["b", "a"]]
relevant = ["a", "b", "t", "a"]
rec, mrr = recall_mrr(ranked, relevant, 3)
print(f"  recall@3 = {rec:.2f} (q1 rank 1, q2 rank 3, q3 rank 4 = miss, q4 rank 2), MRR = {mrr:.3f}")
assert rec == 0.75 and abs(mrr - (1 + 1 / 3 + 1 / 4 + 1 / 2) / 4) < 1e-9


# ---- Exercise 9: a held-out question set the glossary was never tuned on ----
HELD_OUT = [
    ("If my order goes missing an item, do I need to send a picture?", "refund-policy", "upload a photo"),
    ("Can a delivery partner start working at midnight?", "delivery-sop", "06:00 and 23:30"),
    ("What happens if a rider has a crash during a delivery?", "delivery-sop", "SOS button"),
    ("Which tax registration does a restaurant need to join?", "restaurant-onboarding", "GST registration"),
    ("Is the delivery fee included when we calculate commission?", "restaurant-onboarding", "excludes delivery fees"),
    ("For how long do we keep support chats?", "data-retention", "1 year"),
    ("Do analysts see customer email addresses unmasked?", "data-retention", "masked emails"),
    ("On which business day do the books close?", "finance-close", "fifth business day"),
]
title("exercise 9: held-out questions (never used to tune the glossary or the answerer)")
docs = {k: v for k, v in load_docs().items() if "superseded" not in v[2]["version"]}
chunks = [c for i, (t, secs, m) in docs.items() for c in rag.chunk_sections(i, t, secs, m)]
r = rag.Retriever(chunks, rag.TfidfEmbedder())
gold = [(q, d, None, p) for q, d, p in HELD_OUT]
rows = {}
for name, fn in [("bm25", lambda q, k: r.keyword(q, k)), ("hybrid", lambda q, k: r.hybrid(q, k)),
                 ("hybrid + glossary", lambda q, k: r.hybrid(rag.expand_query(q), k))]:
    rows[name] = rag.evaluate(fn, gold, k=3)
    print(f"  {name:18s} recall@3 {rows[name]['recall@k']:.2f}  MRR {rows[name]['mrr']:.2f}  misses {rows[name]['misses']}")
tuned = rag.evaluate(lambda q, k: r.hybrid(rag.expand_query(q), k), corpus.GOLDEN, k=3)["recall@k"]
print(f"  tuned golden set: {tuned:.2f}. Report the held-out number; with only 8 questions one miss moves recall by 0.125,")
print("  so grow the held-out set from real user questions (logs) before trusting small differences.")
assert len(HELD_OUT) == 8 and all(0 <= v["recall@k"] <= 1 for v in rows.values())


# ---- Exercise 12: a guard for assistant-written SQL ----
ALLOWED = {"orders", "customers", "restaurants"}


def guard(sql, max_rows=1000):
    """Return (ok, reason, safe_sql). One statement, SELECT only, known tables, LIMIT enforced."""
    try:
        trees = sqlglot.parse(sql, read="duckdb")
    except sqlglot.errors.ParseError:
        return False, "parse error", None
    if len(trees) != 1:
        return False, "more than one statement", None
    t = trees[0]
    if not isinstance(t, (exp.Select, exp.Union)):
        return False, f"not read-only ({type(t).__name__})", None
    ctes = {c.alias_or_name for c in t.find_all(exp.CTE)}
    tables = {x.name for x in t.find_all(exp.Table)} - ctes
    if tables - ALLOWED:
        return False, f"unknown tables {sorted(tables - ALLOWED)}", None
    if t.args.get("limit") is None:
        t = t.limit(max_rows)
    return True, "ok", t.sql("duckdb")


title("exercise 12: SQL guard")
cases = {"SELECT city, count(*) FROM orders GROUP BY city": True,
         "SELECT * FROM orders; DROP TABLE orders": False,
         "UPDATE orders SET amount = 0": False,
         "SELECT * FROM salaries": False,
         "WITH x AS (SELECT * FROM orders) SELECT * FROM x LIMIT 5": True}
for sql, want in cases.items():
    ok, why, safe = guard(sql)
    print(f"  {'ALLOW' if ok else 'BLOCK'} {why:28s} {safe or sql}")
    assert ok == want
assert guard(next(iter(cases)))[2].endswith("LIMIT 1000")


# ---- Exercise 16: PSI from scratch ----
def psi(expected, actual, bins=10):
    edges = np.quantile(expected, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.histogram(expected, edges)[0] / len(expected)
    a = np.histogram(actual, edges)[0] / len(actual)
    e, a = np.clip(e, 1e-6, None), np.clip(a, 1e-6, None)
    return float(np.sum((a - e) * np.log(a / e)))


title("exercise 16: PSI")
rng = np.random.default_rng(7)
base = rng.gamma(2.0, 1.5, 20000)
same, shifted = rng.gamma(2.0, 1.5, 5000), rng.gamma(2.0, 1.5, 5000) + 1.5
p1, p2 = psi(base, same), psi(base, shifted)
print(f"  same distribution PSI {p1:.3f} (< 0.1: stable); shifted by 1.5 km PSI {p2:.3f} (> 0.25: investigate)")
assert p1 < 0.1 and p2 > 0.25


# ---- Exercise 18: incremental re-embedding plan from content hashes ----
def plan(live_hashes, new_chunks):
    new = {c.id: rag.content_hash(c.text) for c in new_chunks}
    embed = sorted(i for i, h in new.items() if live_hashes.get(i) != h)
    delete = sorted(set(live_hashes) - set(new))
    return embed, delete, len(new) - len(embed)


title("exercise 18: incremental plan")
old = [rag.Chunk("p#A", "p", "A", "Refund within 48 hours."), rag.Chunk("p#B", "p", "B", "Vouchers for late orders."),
       rag.Chunk("p#C", "p", "C", "Old section.")]
new = [rag.Chunk("p#A", "p", "A", "Refund within 72 hours."), rag.Chunk("p#B", "p", "B", "Vouchers for late orders."),
       rag.Chunk("p#D", "p", "D", "New section.")]
embed, delete, unchanged = plan({c.id: rag.content_hash(c.text) for c in old}, new)
print(f"  embed {embed}, delete {delete}, unchanged {unchanged}")
assert embed == ["p#A", "p#D"] and delete == ["p#C"] and unchanged == 1

print("\nall checked solutions passed")
