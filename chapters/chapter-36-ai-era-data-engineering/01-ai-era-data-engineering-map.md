# 01: The AI-Era Data Engineering Map

> A data engineer in 2026 does three AI jobs on top of the classic ones: puts model calls **inside pipelines**, serves data **to** models and agents, and **governs** the traffic between them. None of them replaces the fundamentals. All of them punish weak fundamentals.

---

## 1. Three jobs
| Job | What it looks like at FoodRun | Lessons |
|---|---|---|
| **AI in pipelines** | Label 1M reviews a month by complaint type; extract dish and refund request; summarise tickets for ops | 02, 03, 04 |
| **Data for AI** | An ops agent answers "why are Pune complaints up?" from governed metrics, not from guessed SQL | 05, 06, 09 |
| **Governing AI** | One gateway for every model call: budgets per team, PII removed, every call logged | 07, 08 |

Ch 21 covered a fourth job, **retrieval for AI** (RAG, embeddings, vector search). Together they make up what job ads call "AI data engineering".

## 2. What is different about an LLM step
An LLM call is a function like any other in a pipeline, with five awkward properties:

| Property | What breaks | The data-engineering answer |
|---|---|---|
| **Paid per token** | A `SELECT` over a big table becomes a bill | Filter first, dedupe, cache, materialise, batch API (lessons 02, 04) |
| **Slow and rate-limited** | Row-by-row loops take hours; 429s | Bounded concurrency, backoff, batch jobs (02) |
| **Non-deterministic** | Re-runs change answers; tests flake | Content-hash cache keyed by model + prompt version; freeze outputs (02) |
| **Sometimes wrong, never says so** | Bad labels flow into dashboards | Gold sets, per-class metrics, eval gates, confidence routing (03) |
| **Takes instructions from its input** | A review saying "ignore previous instructions" | Treat input as data; redact; flag; restrict tools (06, 07) |

## 3. What did not change
- **Idempotency:** a re-run must not pay again or double-count (lab 02 run 3: 0 calls).
- **Incremental processing:** only new rows go to the model (lab 02 run 2).
- **Data quality:** an LLM label is a column that needs tests like any other (lab 03).
- **Access control:** an agent is a user with credentials; give it the least it needs (lab 06).
- **Cost control:** FinOps from Ch 26 applies, with tokens as the unit (lab 02 projection).

## 4. Vocabulary you will hear
| Term | Meaning |
|---|---|
| **Structured outputs** | The API constrains the reply to a JSON schema you give it |
| **Batch API** | Submit many requests, get results later (Anthropic: up to 24 h, usually under 1 h) at 50% of the price |
| **Prompt caching** | The provider caches a long, repeated prompt prefix; cached reads are much cheaper (Opus 5.5: $0.20 vs $4 per million input tokens) |
| **AI functions** | SQL functions that call a model per row: `ai_classify`, `AI_CLASSIFY`, `AI.CLASSIFY` |
| **Semantic layer** | Governed metric and dimension definitions compiled to SQL (Ch 30) |
| **MCP** | Model Context Protocol: a standard way for AI apps to call tools and read resources on a server you run |
| **AI gateway** | A proxy in front of model providers for routing, budgets, redaction, logging |
| **Eval / eval gate** | A scored test set; a CI step that blocks a prompt or model change that scores worse |
| **Agent** | A model that chooses its own tool calls over several turns to finish a task |

## 5. How this chapter runs without an API key
`MockLLM` reads the review inside `<review>...</review>`, works out the label a careful person would give, then adds realistic trouble, deterministically per (model, prompt version, review):

| Behaviour | Rate | Teaches |
|---|---|---|
| 429 on first attempt | ~4% | Backoff and retries |
| Truncated JSON on first attempt | ~1% | Retry on parse failure |
| JSON inside ```json fences | ~3% | Cheap local repair |
| Label in the wrong case ("Late Delivery") | ~2% | Normalise before validating |
| Confidently wrong label | 3% / 5% / 9% for the simulated Opus / Sonnet / Haiku | Evaluation |
| Label outside the list, every time | ~0.4% | Dead-letter queue |

The point is the plumbing. Swap `MockLLM` for [real/claude_classify.py](project/real/claude_classify.py) and the rest of the pipeline stays the same.

## Check yourself
1. Name the three AI jobs and one FoodRun example of each.
2. Which property of LLM calls does a content-hash cache address, and which does it not?
3. Why is "the model will tell us when it is unsure" not a quality strategy?

---

**Next:** [02: LLM Calls Inside Pipelines](02-llm-calls-inside-pipelines.md)
