# 14: Practice Plan and Checklist

## 2-week plan (about 1.5 hours a day)
| Day | Do | Done when |
|---|---|---|
| 1 | Lesson 01; run `./run_local.sh` | You can name the three AI jobs and the five awkward properties of LLM calls |
| 2–3 | Lesson 02; lab 02; exercises 1, 2 | You can explain every column of lab 02's run table and the cost projection |
| 4 | Lesson 03; lab 03; exercise 3 | You can explain why the v2 prompt failed and pick a confidence threshold |
| 5 | Lesson 04; lab 04; exercise 7 | You can say why query B made 3,633 calls and fix it |
| 6–7 | Lesson 05; lab 05; exercise 4 | You can list the 7 guard checks and why 5 answers were still wrong |
| 8 | Lesson 06; lab 06; exercise 5 | You can add a tool to the MCP server and call it |
| 9 | Lesson 07; lab 07; exercise 6 | You can draw the gateway's request path from memory |
| 10 | Lessons 08–09; lab 08; exercises 8, 10 | You can review an AI-written PySpark job and list what an agent needs from a platform |
| 11–12 | Mini project (lesson 10) | All 8 checks pass and you can tell the 2-minute story |
| 13 | Exercises 9, 11; optional 12 with an API key or warehouse account | You have a one-page LLM-vs-classifier decision |
| 14 | Interview questions 1–35 aloud | You can answer Q6, Q8, Q23 and Q35 in 2 minutes each |

## Roadmap checklist
- [ ] I can design an LLM step in a batch pipeline with caching, concurrency, retries, validation and a DLQ
- [ ] I can estimate token cost and cut it with dedupe, caching, filtering, batch APIs and model choice
- [ ] I can build a gold set and evaluate labels with per-class metrics and a confusion matrix
- [ ] I can gate prompt and model changes in CI and route low-confidence outputs to people
- [ ] I can use Databricks, Snowflake and BigQuery AI functions without the per-row cost trap
- [ ] I can guard model-written SQL and measure execution accuracy
- [ ] I can explain why a semantic layer makes natural-language analytics trustworthy
- [ ] I can build and secure an MCP server over a warehouse
- [ ] I can design an AI gateway with budgets, redaction, rate limits, fallback and audit
- [ ] I can review AI-generated data code and set team rules for assistants and agents
- [ ] I can assess whether a data platform is agent-ready

## Practice project ideas
1. Point the mini project at your own data: GitHub issues, app-store reviews or support tickets you are allowed to use, with a 200-row gold set you label yourself.
2. Put the FoodRun MCP server behind Streamable HTTP with a simple token check and connect it to Claude Code.
3. Implement the semantic layer in dbt (MetricFlow) or Cube and point `query_metrics` at it.

---

**Next chapter:** [Chapter 37: Real-Cloud Labs](../chapter-37-real-cloud-labs/README.md)
