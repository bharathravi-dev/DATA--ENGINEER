# 10: Exercises

Work in [project/](project/). ⭐ = core, ⭐⭐ = stretch. Exercises marked ✅ have a checked solution in [solutions/solutions.py](project/solutions/solutions.py).

## LLM basics (lesson 01)
1. ⭐ Train the lab's BPE tokenizer with vocab sizes 300, 600 and 2000. Plot tokens per word for the English refund sentence and an order id. What changes and why?
2. ⭐ Budget: 50k questions/month, 4 chunks × 180 tokens, 120-token question+rules, 250-token answers. Compute monthly cost at example prices of 3 / 15 per 1M tokens. Then halve the chunks: what's the saving?
3. Write a prompt for extracting `{order_id, issue_type, refund_requested: bool}` from a support email, with two few-shot examples and a JSON schema. List what you'd validate after the model returns.
4. Explain in five lines why "temperature 0" is the default for pipelines and why reruns can still differ.

## Data preparation (lesson 03)
5. ✅ ⭐ Extend `rag.scrub_pii` to Indian PAN numbers and Aadhaar numbers without breaking normal numbers like order ids.
6. ⭐ Add a new document to `corpus.py` with a two-column table. Write a table extractor (pdfplumber or your own) that stores it as Markdown rows, and show retrieval for a question about one row before and after.
7. ✅ ⭐ Compute recall@3 and MRR by hand for a toy example of 4 ranked lists; check against your own function.
8. Break the parser on purpose (change the footer text in `make_pdfs`) and show which test catches it.

## Chunking and retrieval (lesson 04)
9. ✅ ⭐⭐ Write 8 **held-out** questions the glossary was never tuned on. Report bm25, hybrid and hybrid+glossary recall@3 on them next to the golden-set number. What does the gap tell you?
10. ⭐ Implement parent-child retrieval: retrieve 2-sentence windows, return their parent section. Compare recall@3 with section chunks.
11. ⭐⭐ Add weights to RRF (`w_dense`, `w_bm25`) and grid-search them on the golden set, then check on the held-out set.

## Vector databases (lesson 05)
12. ✅ ⭐ Write a SQL guard for assistant-generated SQL: one statement, SELECT only, allowed tables (CTEs allowed), add `LIMIT 1000` if missing.
13. ⭐ In lab 04, plot recall@10 vs query time for HNSW `efSearch` 8–512 and IVF `nprobe` 1–64. Pick settings for a 0.98 recall target.
14. ⭐⭐ With pgvector, create 10,000 chunks across 100 tenants and show that a very selective `WHERE tenant = ...` with an HNSW index can return fewer than `LIMIT` rows. Fix it two ways (raise `hnsw.ef_search`; partial index or partitioning).

## Cloud AI and assistants (lessons 06, 07)
15. Design (no code) a batch job that classifies 2M support tickets with a cloud model: input format, idempotency key, retries, validation, cost estimate, and where the results land.
16. ✅ ⭐ Implement PSI from scratch; show < 0.1 for the same distribution and > 0.25 after a shift.
17. ⭐ Ask an assistant (any you have) for "weekly active customers per city with week-over-week change" on the lab's schema. Run its SQL through the lab's `validate()` with a test you compute independently. Write down every problem you found.

## MLOps and the mini project (lessons 08, 09)
18. ✅ ⭐ Write `plan(live_hashes, new_chunks)` that returns the chunks to embed, the ids to delete, and the unchanged count.
19. ⭐ In lab 07, add a second leaky feature (the order's own delivery time bucket). Show the offline vs production AUC gap and log both runs to MLflow; move the `champion` alias only if the production AUC improves.
20. ⭐⭐ In the mini project, add an answer-level gate: for each golden question the answer must contain the key phrase (or be "I don't know" for unanswerable ones). Publish only if both retrieval and answer gates pass.
21. ⭐⭐ Add erasure to the mini project: removing `finance-close` from the corpus must remove its chunks from the live index in the next run. Prove it with an assertion and a test.
22. ⭐⭐ Design question: the refund policy changes in 14 languages at once. What breaks in the pipeline (tokens, embeddings, glossary, eval set), and what do you change?

---

**Next:** [11: Solutions](11-solutions.md)
