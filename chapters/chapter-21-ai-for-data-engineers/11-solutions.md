# 11: Solutions

Checked solutions (✅) run in [project/solutions/solutions.py](project/solutions/solutions.py); output in [results/solutions.txt](project/results/solutions.txt). The rest are worked answers to compare with yours.

## 1. Tokenizer sizes
Bigger vocabularies learn longer pieces, so tokens per word drop for text like the training data ("refund", "delivery" become single tokens). Order ids stay expensive at every size: digits rarely form frequent pieces. That's why ids and numbers cost more in real models too.

## 2. Budget
In tokens per question: 4 × 180 + 120 = 840 in, 250 out. Cost = 840 × 3/1M + 250 × 15/1M = 0.00252 + 0.00375 = 0.00627; × 50k = **313.5 per month**. With 2 chunks: 480 in → 0.00519 → 259.5: a 17% saving, because output tokens dominate. Shorter answers save more than fewer chunks here.

## 3. Extraction prompt
System rules ("extract only what the email states; use null if absent"), the JSON schema, two examples (one with no order id), then the email inside delimiters marked as data. Validate: JSON parses; `order_id` matches the id pattern and exists in `orders`; `issue_type` is in the allowed set; booleans are booleans. Route failures to a review queue, don't drop them.

## 4. Temperature 0
At 0 the model takes the most likely token each step, so outputs are as repeatable as possible; pipelines need consistent, testable results. Reruns can still differ because of non-deterministic GPU arithmetic, batching on the provider side and model updates behind the same alias, so test properties (valid JSON, allowed labels), not exact strings.

## 5. ✅ PAN and Aadhaar
```python
PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
AADHAAR = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")
```
The word boundaries and exact lengths leave "Order 1234" alone. Real systems add checksums (Aadhaar uses Verhoeff) to cut false positives, and a managed PII detector for names and addresses.

## 6. Tables
Store `| Tier | Commission | Period |` rows as their own chunk with the table caption and document title as the header. Retrieval for "commission period for Standard" then finds a chunk where "Standard", "18%" and "after 90 days" sit on one line; before, the flattened text mixed both rows.

## 7. ✅ recall@3 and MRR
Ranks of the relevant item: 1, 3, 4 (miss at k=3), 2 → recall@3 = 3/4 = 0.75; MRR = (1 + 1/3 + 1/4 + 1/2) / 4 = 0.521.

## 8. Parser break
Change the footer text and the `FOOTER` regex no longer matches, so "Confidential..." lines stay in the sections: `test_pdf_round_trip_recovers_every_section` fails on every document. That's why the round-trip test exists.

## 9. ✅ Held-out questions
On the 8 held-out questions: bm25 0.88, hybrid 1.00, hybrid + glossary 1.00 (see results). Here the glossary neither helped nor hurt, because the held-out questions mostly use document vocabulary. With 8 questions one miss is 0.125 of recall, so this is a sanity check, not proof. Grow the held-out set from real user questions and report it next to the tuned number.

## 10. Parent-child
Index 2-sentence windows, keep `parent_id = doc#section`, retrieve top-k windows, deduplicate parents, send the parent sections to the model. Retrieval precision goes up (small chunks match tightly) while the model still gets the whole section.

## 11. Weighted RRF
`score = w_d/(60+rank_d) + w_b/(60+rank_b)`. On this corpus BM25 deserves more weight (it beat dense in lab 03), but check that the best weights on the golden set also win on the held-out set before believing them.

## 12. ✅ SQL guard
Parse with `sqlglot.parse` (all statements), refuse anything but one `SELECT`/`UNION`, collect table names minus CTE names and check them against an allow-list, then `tree.limit(1000)` if no limit. Still run under a read-only database role: parsers have edge cases, roles don't.

## 13. HNSW/IVF curve
Recall rises and flattens as `efSearch`/`nprobe` grow while latency rises roughly linearly. Choose the smallest setting that meets 0.98 on your data with margin (here HNSW efSearch ≈ 64 or IVF nprobe ≈ 8), and re-check after the data grows.

## 14. Selective filters in pgvector
The HNSW scan returns its `ef_search` nearest candidates (default 40), then Postgres filters by tenant: with 1% of rows matching, you often get 0–1 rows. Fixes: `SET hnsw.ef_search = 400` (slower), iterative scans in newer pgvector ⚠️ VERIFY, a partial index per large tenant, or partition by tenant so each partition's index only holds that tenant's rows.

## 15. Batch classification design
Read the incremental slice of tickets; write JSONL `{custom_id: ticket_id + prompt_version, prompt}` to object storage; submit a batch job; load outputs; validate labels and JSON; `MERGE` into `support.ticket_topics` on `(ticket_id, prompt_version)`. Retries resubmit only missing ids. Cost: tickets × (prompt tokens × in price + ~5 output tokens × out price) × the batch discount ⚠️ VERIFY. Send invalid outputs to a review table.

## 16. ✅ PSI
Bin by quantiles of the expected sample, compare bin proportions with `Σ (a−e) ln(a/e)`, clip zeros. Same distribution ≈ 0.004; shifted by 1.5 km ≈ 2.8.

## 17. Your assistant's SQL
Typical findings: weeks computed with the wrong start day or time zone, `COUNT(customer_id)` instead of `COUNT(DISTINCT ...)`, week-over-week with `LAG` but without partitioning by city, missing weeks with zero activity. A test on a 10-row hand-built table catches most of them.

## 18. ✅ Incremental plan
Hash new chunks; embed ids whose hash differs from live (new or changed); delete live ids not in the new set; unchanged = new − embed. Example: embed `p#A` (changed) and `p#D` (new), delete `p#C`, 1 unchanged.

## 19. A second leak
The order's own delivery time bucket is the label in disguise: offline AUC jumps near 1.0, production (where the value is unknown at prediction time) collapses. Log both; the alias stays on the point-in-time model.

## 20. Answer gate
Loop the golden set through `answer()` against staging; count key phrase hits; unanswerable questions must return the refusal. Gate on both numbers. With the extractive stand-in, set the answer threshold from a baseline run (e.g. ≥ 0.6) and raise it when a real LLM replaces it.

## 21. Erasure
Drop `finance-close` from `docs` before run 4: the hash diff lists its 3 chunk ids in `removed`, `delete()` removes them from staging, publish swaps. Assert `store.count()` fell by 3 and that a restricted-audience search returns no `finance-close` chunk.

## 22. 14 languages
Tokens per question grow (non-Latin scripts), so budgets change; you need a multilingual embedding model (re-embed everything, versioned); the glossary is English-only; the eval set needs questions in each language; PII patterns differ by country; and the "current version" logic must handle 14 versions per policy (`language` in metadata and filters).

---

**Next:** [12: Interview Questions](12-interview-questions.md)
