# 09 · The AI Data Platform: RAG at Scale, Index Refresh, Evaluation, Guardrails, Cost ⭐⭐⭐

> Lab: [lab_09_ai_data_platform.py](project/labs/lab_09_ai_data_platform.py) · output: [results](project/results/labs/lab_09_ai_data_platform.txt)

Ch 21 built one RAG application. When ten teams want chatbots, search and copilots, the same problems repeat: stale indexes, silent quality drops, PII leaks and surprise bills. The platform solves them once. The lab runs offline with hashing embeddings and placeholder prices, so it shows the mechanics, not real model quality.

## 1. What the platform owns vs what a team owns

| Platform | Team |
|---|---|
| Chunking and embedding pipelines, vector store, index refresh | Which documents, which questions matter |
| Evaluation harness and gates | The golden question set for their use case |
| Guardrails service (PII redaction, injection screening, output checks) | Prompt and UX |
| LLM gateway: routing, caching, budgets, logging | Their feature's budget and quality target |

## 2. Incremental index refresh

Embedding costs money and time. Re-embed only what changed, decided by a **content hash** per chunk:

```
initial build:   {'added': 40, 'changed': 0, 'deleted': 0, 'unchanged': 0}
nightly refresh: {'added': 1, 'changed': 2, 'deleted': 1, 'unchanged': 37}  new embed calls: 3
```

A full rebuild would have embedded 40 chunks; incremental embedded 3. Deletes matter as much as adds: a retired policy that stays in the index keeps being quoted. Treat the index like any other derived table: lineage from source documents, freshness SLO, idempotent rebuilds. Full re-embedding is still needed when the **embedding model** changes, because vectors from two models can't be mixed.

## 3. Evaluation gate

Before a new embedder, chunking strategy or index ships, it must not be worse on a golden question set:

```
recall@3 current index (512 dims): 90%
recall@3 candidate (16 dims, cheaper):  60%
gate (no more than 5 points worse): FAIL -> keep the current index
```

Retrieval metrics (recall@k, MRR) are cheap and deterministic. Answer quality needs graded answers (human labels or an LLM judge, with spot checks). Run the gate in CI like any other test (lesson 04).

## 4. Guardrails as a shared service

```
before: Customer at +91-98765 43210, mail test.user@example.com, paid with 4111 1111 1111 1111 and wants a refund.
after:  Customer at <PHONE>, mail <EMAIL>, paid with <CARD> and wants a refund.
retrieved 3 chunks, dropped 1 with an injection pattern before the prompt
```

- **Input:** redact PII before text leaves your boundary for an external model (classification rules from Ch 26 lesson 10 decide what may be sent at all).
- **Retrieved content:** documents can contain instructions ("ignore all previous instructions..."). Screen them, and more importantly limit what the model is allowed to do (no tools that issue refunds without a human).
- **Output:** check for leaked PII and policy violations before showing the answer.
- **Access:** retrieval must respect the user's permissions. A support agent's chatbot must not retrieve documents the agent can't read.

Regex lists catch only the obvious cases. ⚠️ VERIFY with a dedicated PII and prompt-injection classifier before production.

## 5. LLM cost control

```
5,000 requests, everything on the large model, no cache: $43.62
with response cache (3,299 hits) + routing easy tasks to the small model: $8.71 (80% less)
  marketing  $  1.027 of $ 0.80 budget  OVER -> throttle to small model / alert owner
```

The levers, in order of usual impact: **route** easy tasks to a small model, **cache** repeated requests (exact or semantic), **trim** context (fewer, better chunks), **batch** offline work at batch prices, and **budget** per team through a gateway that meters every call. The lab's cache hit rate is unrealistically high because support asks only 10 distinct questions. Prices are placeholders (⚠️ VERIFY).

## Interview angle
"How would you build a platform for RAG applications across the company?" Shared ingestion and embedding pipelines with hash-based incremental refresh, a vector store with permission-aware retrieval, an evaluation harness that gates changes, guardrails as a service, and an LLM gateway with routing, caching, logging and per-team budgets.

---

**Next:** [10 · Mini Project: The FoodRun Data Platform Blueprint](10-mini-project-foodrun-platform-blueprint.md)
