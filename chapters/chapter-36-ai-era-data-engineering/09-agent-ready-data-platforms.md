# 09: Agent-Ready Data Platforms

> Agents are a new kind of consumer: fast, tireless, literal, and unable to ask a colleague what a column means. What helps them is what always helped people: clear names, documented metrics, contracts, permissions and observability. The difference is that agents fail faster and at scale when those are missing.

---

## 1. What an agent needs from your platform
| Need | Platform feature | Earlier chapter |
|---|---|---|
| Know what exists | Catalog with table and column descriptions, owners, freshness | Ch 20 |
| Know what numbers mean | Semantic layer: metrics, dimensions, definitions | Ch 30, lesson 05 |
| Trust the data | Data contracts, quality checks, freshness SLAs visible through metadata | Ch 20, Ch 25 |
| Ask safely | MCP server / API with read-only, capped, audited tools | lesson 06 |
| See only what it should | Per-user identity passed through, row/column security, masking | Ch 26, Ch 30 |
| Not run up a bill | Query cost limits, gateway budgets | lesson 07 |
| Be debuggable | Logs of questions, tool calls, SQL and results; lineage | Ch 20 |

## 2. Metadata is now a product
An agent picks tables and columns by reading descriptions. Bad metadata gives confident wrong answers.
```yaml
# good column documentation (dbt-style)
- name: amount
  description: "Order value in INR including taxes, excluding delivery fee. Use delivered orders for GMV."
  meta: {pii: false, unit: INR}
- name: delivery_minutes
  description: "Minutes from order placed to delivered. NULL for cancelled orders."
```
Rules: say the unit, the grain, the NULL meaning and the common filter. Mark PII. Mark deprecated tables. Name tables by business meaning (`fct_orders`, `dim_restaurants`), not by source system.

## 3. Freshness and quality as signals
Expose freshness and test status through the same interface the agent uses (a resource or a tool field: `"freshness": "2026-12-08 06:00 IST", "tests": "pass"`). An agent, like an analyst, should say "data is 2 days old" rather than present stale numbers as current.

## 4. Identity and permissions
- **Pass the user through:** the agent acts on behalf of a person; the warehouse should apply that person's grants (OAuth on-behalf-of, or row-level security keyed on the user).
- **Service identities for automated agents** get the minimum grants, separate from humans, and are reviewed like any service account.
- **Writes need a human:** reads can be autonomous; writes (refunds, emails, table changes) go through separate tools with confirmation.

## 5. Observability for agent traffic
Log per request: user, agent, question, tools called with arguments, SQL executed, rows returned, tokens and cost, latency, and the final answer. Review weekly: the most common refused requests (semantic-layer backlog), the slowest tools, the questions answered wrongly.

## 6. Reference architecture (FoodRun)
```
  sources ─► bronze ─► silver ─► gold (dbt models + tests + docs)
                                   │
                    semantic layer (metrics, dimensions) ── catalog (descriptions, owners, freshness, PII tags)
                                   │                                │
                     MCP server / API (read-only, capped, audited, per-user auth)
                                   │
           AI gateway (budgets, redaction, routing, logs) ─── model providers
                                   │
         agents: ops assistant · analyst copilot · support summariser · data-quality triage
```

## 7. Readiness checklist
- [ ] Every gold table and column used by agents has a description, unit and owner
- [ ] Core business metrics are defined once in a semantic layer
- [ ] Agents query through a governed interface, never with a broad service account
- [ ] PII is tagged and masked for agent identities
- [ ] Freshness and test status are visible to the agent
- [ ] All agent queries and tool calls are logged and reviewed
- [ ] Model traffic goes through a gateway with budgets
- [ ] There is an eval set of real questions with correct answers, run on every change

## Check yourself
1. An agent answered "GMV last week" with a number 8% too high. List three platform causes.
2. Why pass the user's identity through instead of using one agent service account?
3. What would you put in a `foodrun://freshness` resource?

---

**Next:** [10: Mini Project: FoodRun Review Insights](10-mini-project-foodrun-review-insights.md)
