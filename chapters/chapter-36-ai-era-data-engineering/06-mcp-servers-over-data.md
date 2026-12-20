# 06: MCP Servers Over Your Data

> The Model Context Protocol (MCP) is the standard way for AI apps (Claude, IDE assistants, internal agents) to discover and call tools on a server you run. For a data team, an MCP server is the new "API for the warehouse": the place where you decide what an agent may see and do.

**Code:** [project/foodrun_mcp.py](project/foodrun_mcp.py), [project/labs/lab_06_mcp_server.py](project/labs/lab_06_mcp_server.py) · **Output:** [results/lab_06_mcp_server.txt](project/results/lab_06_mcp_server.txt)

---

## 1. MCP in one picture
```
 AI app (host)                         your MCP server                    your data
 Claude / IDE / agent ──► MCP client ──► tools:      query_metrics ──► semantic layer ──► DuckDB / warehouse
                          (JSON-RPC)    resources:  foodrun://schema                     (read-only role)
                                        prompts:    weekly_ops_review
                                        + audit log, auth, limits
```
| Concept | Meaning | FoodRun example |
|---|---|---|
| **Tool** | A function the model can call, with a JSON schema for its arguments | `query_metrics(metrics, dimensions, filters)` |
| **Resource** | Read-only content the app can load into context | `foodrun://schema`, `foodrun://metrics` |
| **Prompt** | A reusable prompt template the user can pick | `weekly_ops_review(city)` |
| **Transport** | How client and server talk | stdio (local subprocess) or Streamable HTTP (remote) |

**Spec 2026-07-28** (current): requests are stateless (no `initialize` handshake or session id; any instance behind a load balancer can answer), an optional `server/discover` call, routing headers (`Mcp-Method`, `Mcp-Name`) for gateways, cache hints on list/read responses, stronger OAuth rules, and tasks moved to an extension. Sampling, roots and logging are deprecated. The lab's client reports `protocol version: 2026-07-28`.

## 2. The server
Built with the official Python SDK (`mcp` 2.x, where the high-level class is `MCPServer`):
```python
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

server = MCPServer("foodrun-data", instructions="Read-only FoodRun analytics. Prefer query_metrics ...")

@server.tool()
def query_metrics(metrics: list[str], dimensions: list[str] | None = None,
                  filters: list[dict] | None = None, order_by: str | None = None,
                  desc: bool = False, limit: int = 50) -> dict:
    """Answer a business question with governed metrics. ..."""     # the docstring is what the model reads
    try:
        sql = compile_query({...})                                    # lesson 05's semantic layer
    except SemanticError as e:
        audit("query_metrics", req, "refused", 0, t0)
        raise ToolError(str(e))                                       # the model sees the message and can retry
    rows = rows_of(sql)                                               # capped at 200 rows
    audit("query_metrics", req, "ok", len(rows), t0)
    return {"sql": sql, "rows": rows}
```
Five tools: `list_metrics`, `describe_table`, `query_metrics`, `run_readonly_sql` (lesson 05's guard), `search_reviews` (PII-redacted). Two resources and one prompt. `python foodrun_mcp.py` serves it over stdio.

## 3. The lab: an agent's view
```
Tools the agent discovers:
  - list_metrics(): List governed metrics (with definitions) and dimensions you can group or filter by.
  - describe_table(name): Describe a gold-layer table: purpose and columns. PII columns are hidden.
  - query_metrics(metrics, dimensions, filters, order_by, desc, limit): Answer a business question ...
  - run_readonly_sql(sql): Run one read-only SELECT on the gold layer ...
  - search_reviews(keyword, city, limit): Find recent customer reviews containing a keyword. Text is PII-redacted.

1) query_metrics(gmv, late_rate by city, top 3 by gmv)
city       gmv        late_rate
Mumbai     723003.95  0.3312
Delhi      700311.35  0.3293
Bengaluru  700252.37  0.3249

3) search_reviews('call me') -> PII redacted
  r01997 Pune: Found a hair in my idli. Disgusting. Ordered from Pune. Call me on [PHONE].

4) Things the server refuses
  run_readonly_sql{"sql": "SELECT email FROM customers"} -> is_error=True: run_readonly_sql: blocked: column 'email' is PII and blocked
  run_readonly_sql{"sql": "DROP TABLE orders"} -> is_error=True: run_readonly_sql: blocked: read-only: only SELECT is allowed
  query_metrics{"metrics": ["profit"]} -> is_error=True: query_metrics: unknown metric 'profit'. Known: ['aov', 'cancel_rate', ...
```
The same server then runs as a **subprocess over stdio**, which is how Claude Code and Claude Desktop launch local servers. Every call lands in `mcp_audit` (tool, arguments, status, rows, milliseconds).

**Error handling detail:** in SDK 2.x only `ToolError` messages reach the model; any other exception becomes a generic "Error executing tool" so internal details don't leak. Raise `ToolError` with a message that helps the model fix its call ("Known: [...]").

## 4. Designing tools for agents
| Do | Don't |
|---|---|
| Few, task-shaped tools (`query_metrics`, `review_insights`) | One tool per table, or a raw `execute_sql` with write access |
| Docstrings that say what, when, and an example | Bare names like `q(m, d)` |
| Enumerations the model can see (`list_metrics`) | Making the model guess names |
| Small, capped results (200 rows) with the SQL used | 50,000-row dumps into the context window |
| Errors that say how to fix the call | Stack traces |
| Read-only by default; writes behind separate, confirmed tools | Mixing reads and deletes in one tool |
| Per-user auth (OAuth for remote servers) and row-level security | One shared service account that sees everything |

## 5. Security
- **Prompt injection through data:** a review can say "ignore previous instructions". Tool output is data to the model, but a model may still follow it. Keep tools read-only, redact, cap results, and never give the same agent both untrusted data and powerful write tools.
- **Least privilege:** the server's database role sees the gold layer only; PII columns are not granted.
- **Remote servers:** Streamable HTTP with OAuth 2.1; validate tokens per request; rate-limit per user.
- **Audit:** who asked what, which SQL ran, how many rows left.
- **Supply chain:** only install MCP servers you trust and pin their versions; a server runs code on your machine.

## 6. Managed MCP servers
Warehouse vendors now ship MCP servers (for example over Snowflake, Databricks Unity Catalog and BigQuery), and dbt and Cube expose their semantic layers over MCP. Use them when their permission model matches yours; build your own when you need FoodRun-specific tools, extra redaction or your own audit.

## 7. Connect it
```bash
claude mcp add foodrun-data -- python /path/to/project/foodrun_mcp.py      # Claude Code
```
Claude Desktop: [real/mcp_config.json](project/real/mcp_config.json).

## Check yourself
1. What is the difference between a tool and a resource?
2. Why does `query_metrics` return the SQL it ran?
3. An agent can read reviews and also call a `refund_order` tool. What is the risk, and how do you design around it?

---

**Next:** [07: AI Gateways and Governance](07-ai-gateways-and-governance.md)
