# Real-provider versions (NOT RUN here)

The labs use a simulated model so they run anywhere for free. These files show the same steps against
real services. They were **not run** while writing the course (no API keys or cloud accounts). Check
each provider's current docs before using them; names and prices change.

| File | What it does |
|---|---|
| `claude_classify.py` | The lab 02 pipeline against the Claude API: structured outputs into the same `ReviewLabel` model, bounded concurrency, the SDK's built-in retries, refusal handling, server-side fallback |
| `claude_batch.py` | The same job through the Message Batches API (asynchronous, 50% of standard price) |
| `ai_sql_functions.sql` | Lab 04 in Databricks SQL, Snowflake Cortex and BigQuery |
| `mcp_config.json` | Register `foodrun_mcp.py` with Claude Desktop; the `claude mcp add` line for Claude Code is below |

## Credentials

On your own machine, sign in once with `ant auth login` (the Anthropic CLI) or set `ANTHROPIC_API_KEY`.
The SDK picks up either. Never paste keys into code or notebooks.

## Claude Code

```bash
claude mcp add foodrun-data -- python /path/to/project/foodrun_mcp.py
```
