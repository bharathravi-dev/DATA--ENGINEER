# Chapter 36 project: AI-era data engineering for FoodRun

Everything runs locally with Python 3.10+ and no API key: `./run_local.sh` (about a minute).

| Path | What it is |
|---|---|
| `common.py` | FoodRun reviews with gold labels, `MockLLM` (simulated model API), prices, helpers |
| `ai_pipeline.py` | Reusable LLM-in-pipeline engine: prompt, cache, semaphore, retries, repair, validation, DLQ |
| `evals.py` | Gold set, rules and TF-IDF baselines, metrics, eval gate |
| `foodrun_db.py` | Small FoodRun gold warehouse in DuckDB (orders, restaurants, customers, cities) |
| `semantic.py` | Tiny semantic layer (YAML metrics/dimensions) and SQL compiler |
| `sql_guard.py` | Guardrails for model-written SQL (sqlglot) |
| `redact.py` | PII redaction and prompt-injection flags |
| `foodrun_mcp.py` | Real MCP server (official SDK 2.3); `python foodrun_mcp.py` serves over stdio |
| `gateway.py` | Minimal AI gateway: budgets, rate limits, redaction, cache, fallback, audit |
| `code_review.py` | Static checks for AI-generated SQL and PySpark |
| `labs/lab_02 … lab_08` | One lab per lesson 02–08 |
| `mini_project/foodrun_review_insights.py` | Lesson 10 |
| `solutions/solutions.py` | Exercises 1–6 |
| `tests/` | 15 pytest tests |
| `fixtures/` | Text-to-SQL cases and AI-written code samples (hand-written, labelled as such) |
| `real/` | Claude API, Batch API, warehouse AI SQL and MCP config (**NOT RUN here**) |
| `results/` | Outputs of the last run |

**Simulated:** model answers, accuracy and token counts. **Real:** everything else.
