# 13: Interview Questions

> AI and data questions asked for senior data engineer and architect roles in 2026. 🟢 basic · 🟡 intermediate · 🔴 advanced. The lesson number is in brackets.

## A. LLMs inside pipelines (Q1–Q9)

**Q1 🟢 What makes an LLM call different from any other transformation in a pipeline?** *(01)*
It is paid per token, slow and rate-limited, non-deterministic, sometimes wrong without saying so, and it can follow instructions hidden in its input. Each property needs a data-engineering answer: dedupe/cache, concurrency/backoff, versioned caching, evaluation, input handling.

**Q2 🟢 How do you make an LLM step idempotent?** *(02)*
Cache results keyed by a hash of model + prompt version + normalised input (+ parameters), store the cache durably, and only send rows not yet labelled for that version. Lab 02: the re-run made 0 calls.

**Q3 🟡 What goes in the cache key and why?** *(02)*
Everything that can change the answer: model id, prompt version, normalised input, label list and decoding settings. Missing the prompt version means a new prompt silently serves old answers.

**Q4 🟡 How do you handle malformed model output?** *(02)*
Use structured outputs where available, then validate with a schema anyway. Repair cheap problems locally (code fences, label casing), retry on parse or schema failure, and send rows that still fail after N attempts to a dead-letter queue. Lab 02: 93 repaired free, 36 retried, 9 dead-lettered.

**Q5 🟡 How do you speed up 1M LLM calls without getting rate-limited?** *(02)*
Async I/O with a semaphore sized below the provider's request and token limits, exponential backoff with jitter that honours `retry-after`, and the batch API when results can wait. Lab 02: 7.0 s at concurrency 1, 0.5 s at 16.

**Q6 🟡 Estimate the monthly cost of labelling 1M reviews.** *(02)*
Calls × (input tokens × input price + output tokens × output price). At 141/30 tokens on Opus 5.5 ($4/$20 per million): $1,164; minus 34% duplicates: about $770; with the Batch API's 50%: about $385. On Haiku 5.5 about $10. Then check the cheaper model passes the eval.

**Q7 🟡 Real-time calls or a batch API?** *(02)*
Batch for anything that can wait (nightly labels, backfills): 50% cheaper and no rate-limit juggling. Real-time when a user or process is waiting, with a timeout, a smaller model and a fallback.

**Q8 🔴 A prompt change is requested. What does it cost and how do you roll it out?** *(02, 03)*
A new prompt version invalidates the cache, so labelling everything again is a backfill (lab 02 run 4: $1.47 per 2,000 rows). Score it on the gold set first (lab 10: 247 calls, $0.28), gate it in CI, then backfill in batches or only label new rows with v2 and record the switch date.

**Q9 🔴 How do you reduce token cost without losing quality?** *(02)*
Dedupe and cache, filter rows that don't need a model, shorten output (JSON, no explanations), put long shared instructions in a cached prompt prefix, use the batch API, and try a smaller model or lower effort and keep it only if it passes the eval.

## B. Evaluation (Q10–Q15)

**Q10 🟢 How do you know LLM labels are correct?** *(03)*
Compare them to a frozen, stratified, human-labelled gold set using per-class precision, recall and macro F1, and keep sampling production outputs for human review.

**Q11 🟡 Why per-class metrics and not just accuracy?** *(03)*
Averages hide broken classes. Lab 03: the simulated Haiku had 0.90 accuracy but 0.78 recall on payment complaints; a prompt change dropped rider recall from 0.98 to 0.42.

**Q12 🟡 What is an eval gate?** *(03)*
A CI step that runs the gold set on any prompt, model or parsing change and fails the build if metrics fall below thresholds (here macro F1 ≥ 0.90, every class recall ≥ 0.85, refund recall ≥ 0.95).

**Q13 🟡 Why always build a non-LLM baseline?** *(03)*
If rules or a small classifier already pass the gate, they are cheaper, faster and deterministic. Lab 03: keyword rules scored 0.55; TF-IDF scored 1.00 on template data. The LLM must earn its cost.

**Q14 🟡 How do you use model confidence?** *(03)*
Route by threshold: auto-accept above it, send the rest to people. Choose the threshold on the gold set and check that confidence actually separates right from wrong; self-reported confidence is often poorly calibrated.

**Q15 🔴 How do you evaluate free-text outputs like summaries?** *(03)*
A rubric of binary checks scored by people, or by an LLM judge calibrated against 50–100 human-scored examples, with agreement reported and a weekly human sample. Never let a model grade its own output with the same prompt.

## C. AI in the warehouse (Q16–Q19)

**Q16 🟢 Name the AI SQL functions in Databricks, Snowflake and BigQuery.** *(04)*
Databricks: `ai_classify`, `ai_extract`, `ai_query`, `ai_parse_document`. Snowflake Cortex: `AI_CLASSIFY`, `AI_FILTER`, `AI_COMPLETE`, `AI_AGG`, `AI_EXTRACT`. BigQuery: `AI.CLASSIFY`, `AI.IF`, `AI.SCORE`, `AI.GENERATE`, `AI.AGG`.

**Q17 🟡 What is the main cost trap with AI SQL functions?** *(04)*
They call a model per row, sometimes more than once per row. Lab 04: putting the function in SELECT and WHERE made 3,633 calls for 2,000 rows. Filter first, dedupe, materialise into a table, refresh incrementally, and never put them in dashboard views.

**Q18 🟡 How do you estimate an AI SQL job before running it?** *(04)*
Count rows after filters, use the token-count function (`AI_COUNT_TOKENS`, `AI.COUNT_TOKENS`) or average tokens × rows, multiply by price, then run on a 1% sample and evaluate before the full table.

**Q19 🔴 AI functions in the warehouse or your own pipeline?** *(04)*
Warehouse functions: quick, governed by warehouse permissions, good for analysts and moderate volume. Own pipeline: any model, full control of retries, validation, caching and eval gates, better for high-volume production. Many teams use both.

## D. Text-to-SQL and semantic layers (Q20–Q24)

**Q20 🟢 What is execution accuracy?** *(05)*
Run the generated SQL and the gold SQL and compare result sets. It measures whether the answer is right, not whether the SQL looks right or runs.

**Q21 🟡 What guardrails do you put on model-generated SQL?** *(05)*
A read-only role on the gold layer; parse with sqlglot; one statement; SELECT only; table allowlist; schema check of every column; block PII columns even through `SELECT *`; add a LIMIT; statement timeout and cost caps; log everything.

**Q22 🟡 Why do guardrails not fix wrong answers?** *(05)*
The worst errors are valid SQL: a missing `status = 'delivered'`, a timestamp compared to a date, a wrong join key. Lab 05: 5 of 13 answers were silently wrong after the guard.

**Q23 🟡 How does a semantic layer help AI?** *(05)*
The model chooses governed metric and dimension names; a compiler writes the joins and filters people reviewed once. Lab 05: 8/13 correct, 0 wrong, 5 refused, against 5/13 correct and 5 silently wrong for raw SQL.

**Q24 🔴 The semantic layer refuses many questions. What do you do?** *(05, 09)*
Log refusals, rank them by frequency, add the missing metrics and dimensions with owners and tests. Refusals are the backlog; wrong answers are incidents.

## E. MCP and agents (Q25–Q30)

**Q25 🟢 What is MCP?** *(06)*
Model Context Protocol: an open standard for AI apps to discover and call tools, read resources and use prompts on servers you run, over stdio locally or Streamable HTTP remotely.

**Q26 🟡 Tools vs resources vs prompts?** *(06)*
Tools are functions the model calls with JSON arguments (`query_metrics`). Resources are read-only content loaded into context (`foodrun://schema`). Prompts are reusable templates a user selects (`weekly_ops_review`).

**Q27 🟡 What changed in the MCP 2026-07-28 spec?** *(06)*
Stateless requests (no initialize handshake or session id), optional `server/discover`, routing headers for gateways, cache hints on lists and reads, stricter OAuth issuer checks, tasks as an extension, and sampling, roots and logging deprecated.

**Q28 🟡 How do you design MCP tools over a warehouse?** *(06)*
Few task-shaped, read-only tools; clear docstrings with examples; discoverable names (`list_metrics`); capped results that include the SQL used; errors that explain how to fix the call; per-user auth; audit every call.

**Q29 🔴 What are the security risks of an MCP server over company data?** *(06, 07)*
Over-broad credentials, PII exposure, prompt injection through data, unbounded result sizes, write tools reachable by an agent reading untrusted text, and untrusted third-party servers. Mitigate with least privilege, masking, read-only defaults, caps, separated write paths with confirmation, audit and pinned trusted servers.

**Q30 🔴 What makes a data platform "agent-ready"?** *(09)*
Documented tables and columns (unit, grain, NULL meaning, PII), a semantic layer, contracts and visible freshness/quality, a governed query interface with per-user identity, cost limits, and full logging of agent questions, tool calls and SQL, plus an eval set of real questions.

## F. Governance and AI-assisted engineering (Q31–Q35)

**Q31 🟢 What is an AI gateway?** *(07)*
A proxy in front of model providers that handles identity, model allowlists, PII redaction, caching, rate limits, budgets, routing and fallback, and logs every call.

**Q32 🟡 How do you stop one team from burning the AI budget?** *(07)*
Per-team keys through a gateway with daily budgets, alerts at 80% and a hard stop at 100%, plus rate limits. Lab 07: growth hit 402 after 126 calls.

**Q33 🟡 How do you keep PII from reaching a model provider?** *(07)*
Redact at the gateway or in the pipeline before the call (regex for structured PII, NER or provider redaction for names), log hashes not raw prompts, choose providers and regions your data policy allows.

**Q34 🟡 How do you review AI-generated SQL and PySpark?** *(08)*
Automate the mechanical checks (no WHERE on DELETE/UPDATE, cartesian joins, NOT IN with NULLs, non-sargable filters, collect/toPandas, Python UDFs, overwrite without dynamic partitions, secrets), then review grain, joins and business rules like any PR, and test on staging volumes.

**Q35 🔴 Design an LLM labelling platform for 10M support tickets a month.** *(02, 03, 07, 10)*
Ingest to bronze; redact PII; incremental selection of unlabelled tickets; dedupe and cache by model + prompt version + text; batch API for the nightly bulk and real-time calls only for urgent routing; schema validation, repair, retries, DLQ; labels with model, version and confidence in silver; eval gate on a frozen gold set for every change; confidence routing to agents; daily gold aggregates for dashboards; an MCP tool for the ops assistant; all calls through a gateway with team budgets; monitoring of label distribution, DLQ rate and cost per thousand tickets. Present cost per model and the quality table before choosing the model.

---

## Rapid fire
| Question | Answer |
|---|---|
| Batch API discount (Anthropic)? | 50% |
| Cache key must include? | Model, prompt version, normalised input, parameters |
| Where do failed rows go? | Dead-letter queue with the error |
| Metric that hides broken classes? | Accuracy |
| Text-to-SQL metric? | Execution accuracy |
| Library to parse and check SQL in Python? | sqlglot |
| MCP local transport? | stdio |
| MCP remote transport? | Streamable HTTP |
| Current MCP spec version? | 2026-07-28 |
| Snowflake classify function? | `AI_CLASSIFY` |
| BigQuery yes/no filter function? | `AI.IF` |
| Databricks general prompt function? | `ai_query` |
| Gateway status when budget is exhausted (lab 07)? | 402 |
| Safer alternative to `NOT IN (subquery)`? | `NOT EXISTS` |
| Overwrite only touched partitions in Spark? | `spark.sql.sources.partitionOverwriteMode=dynamic` |

---

**Next:** [14: Practice Plan and Checklist](14-practice-plan-and-checklist.md)
