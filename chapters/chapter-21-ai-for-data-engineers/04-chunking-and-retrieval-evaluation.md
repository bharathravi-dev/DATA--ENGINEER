# 04: Chunking and Retrieval Evaluation

> Chunk size, chunk boundaries and the retrieval method decide whether the right text reaches the model. There's no universally best setting, so you measure: a golden question set, recall@k and MRR, and a held-out set you never tune on.

## What you'll learn
- Chunking strategies: fixed, sentence windows, structure-aware with context headers
- Dense, keyword (BM25) and hybrid retrieval with reciprocal rank fusion
- Query rewriting; reranking
- Building a golden set; recall@k and MRR; the tuned-on-test trap

**Lab:** [project/labs/lab_03_chunking_and_retrieval.py](project/labs/lab_03_chunking_and_retrieval.py) · output [results/labs/lab_03_chunking_and_retrieval.txt](project/results/labs/lab_03_chunking_and_retrieval.txt)

---

## 1. The golden set
[corpus.py](project/corpus.py) `GOLDEN` has 20 questions **worded the way customers and agents ask**, not the way documents are written ("How much cash can a rider hold?" vs "Partners may carry at most Rs 5,000"). Each has the expected document and a **key phrase** the retrieved chunk must contain. Checking the phrase (not just the document) matters: a chunk from the right document that doesn't contain the answer is a miss.

Build yours from real questions (support tickets, search logs), 50–200 of them, reviewed by someone who knows the answers. Keep it in git and run it in CI like any test.

## 2. Metrics
- **recall@k**: fraction of questions whose answer chunk is in the top k. If it's not retrieved, the model can't use it.
- **MRR** (mean reciprocal rank): average of 1/rank of the first correct chunk. Rewards putting it first.
- For answers (lesson 05): correctness against expected facts, groundedness, refusal rate on unanswerable questions.

## 3. Chunking strategies
| Strategy | How | Good | Bad |
|---|---|---|---|
| Fixed size + overlap | N characters/tokens, overlap M | simple, uniform | cuts answers in half; ignores structure |
| Sentence windows | 2–5 sentences per chunk | clean boundaries | loses the section's context |
| **Structure-aware** | one chunk per section/paragraph, split if too long | answers stay whole | uneven sizes |
| **Contextual header** | prefix each chunk with document title + heading | context words ("Refund Policy", "Eligibility") help retrieval | slightly more tokens |
| Parent-child | retrieve small chunks, send their parent section to the model | precise retrieval, full context | more bookkeeping |

The lab's results (recall@3 / MRR):
```
chunking                        tfidf dense      lsa dense           bm25   hybrid (rrf)
fixed 300 chars, 50 overlap     0.70 / 0.62    0.70 / 0.60    0.75 / 0.67    0.75 / 0.67
fixed 120 chars, 20 overlap     0.55 / 0.53    0.55 / 0.53    0.80 / 0.63    0.60 / 0.56
2-sentence windows              0.65 / 0.64    0.65 / 0.63    0.70 / 0.70    0.70 / 0.67
section + title prefix          0.70 / 0.65    0.70 / 0.65    0.85 / 0.76    0.70 / 0.69
```
Section chunks with the title prefixed win. Small fixed chunks lose most with dense retrieval because each chunk has too few words to embed meaningfully.

## 4. Retrieval methods
- **Dense**: embed the query, nearest neighbours by cosine. Handles paraphrase (with a good neural model).
- **Keyword (BM25)**: term matching weighted by rarity. Exact ids, product names, error codes, numbers.
- **Hybrid**: run both and fuse. **Reciprocal rank fusion** scores each chunk `Σ 1/(60 + rank)` across the rankings: no score normalisation needed, robust. Most vector databases now offer hybrid search natively.

## 5. Query rewriting
With local embeddings, the misses are vocabulary mismatches ("rider" vs "delivery partner", "money back" vs "refund"). A small domain glossary that appends document vocabulary to the query fixes them:
```
tfidf dense    recall@3 0.95      bm25   recall@3 1.00      hybrid (rrf)   recall@3 1.00
```
**But** the glossary was written after looking at these misses, so 1.00 is optimistic: that's tuning on the test set. [solutions.py](project/solutions/solutions.py) (exercise 9) adds 8 held-out questions never used for tuning; report that number. In production the rewriting is done by an LLM ("rewrite this question using our policy vocabulary", or HyDE: generate a hypothetical answer and embed that), or a neural embedding learns the synonyms.

## 6. Reranking
Retrieve 20–50 candidates cheaply, then score each (question, chunk) pair with a **cross-encoder** (e.g. bge-reranker, Cohere Rerank, Bedrock/Vertex rerank APIs ⚠️ VERIFY availability) and keep the top 3–5. Rerankers read the question and chunk together, so they're much more accurate than vector similarity, and too slow to run on the whole corpus. ⚠️ NOT RUN here (needs a model download).

## 7. Tuning loop
1. Fix the golden set and a held-out set.
2. Change one thing (chunking, k, hybrid weight, embedding model, reranker).
3. Measure recall@k and MRR; look at the misses by hand.
4. Keep the change only if held-out improves. Log every run (MLflow works for this too; lesson 08).

## Check yourself
1. Why check for a key phrase rather than just the right document?
2. When does BM25 beat dense retrieval?
3. Compute RRF scores for a chunk ranked 1st by dense and 4th by BM25.
4. What's wrong with reporting recall measured on the questions you used to write the glossary?

---

**Next:** [05: Vector Databases: FAISS, pgvector, Pinecone, Databricks Vector Search](05-vector-databases.md)
