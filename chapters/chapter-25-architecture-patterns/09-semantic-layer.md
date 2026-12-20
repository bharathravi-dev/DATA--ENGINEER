# 09 · Semantic Layer / Metrics Layer ⭐⭐

> Lab: [lab_09_semantic_layer.py](project/labs/lab_09_semantic_layer.py) · tool: [semantic.py](project/semantic.py) · definitions: [metrics.yaml](project/semantic/metrics.yaml)

## 1. The problem: one word, three numbers

Lab 09, same data, same day:

```
marketing (GMV: every order placed)           24,312,781.88
ops (delivered, incl. QA restaurants)         20,125,198.64
finance (delivered - refunds, excl. QA)       19,520,180.93
```

Nobody is lying. Each team wrote "revenue" in its own SQL, in its own BI tool. When two of these numbers show up in one meeting, people stop trusting all of them. Data teams then spend their weeks reconciling numbers instead of building anything.

## 2. The pattern

A **semantic layer** defines business metrics **once**, in version-controlled code, and compiles them to SQL for every consumer: BI dashboards, notebooks, APIs, even LLM assistants (Ch 21 lesson 07).

```yaml
metrics:
  net_revenue:
    owner: finance
    description: Delivered order value minus refunds, by the day the event happened. Excludes QA restaurants.
    expr: "delivered_amount - refunds"
```

Its pieces:
- **Measures:** aggregations on columns (`SUM(amount) FILTER (WHERE type = 'delivered')`).
- **Dimensions:** ways to slice (city, day, cuisine), including joins defined once.
- **Metrics:** business definitions built from measures, each with an **owner**.
- **Always-on filters:** rules that must never be forgotten (exclude QA restaurants).

`semantic.compile_query(["net_revenue", "average_order_value"], ["city"], where="day = DATE '2026-03-01'")` generates the SQL. Its result equals the agreed finance definition exactly (the lab asserts it). Asking for an undefined metric fails loudly instead of silently guessing.

**Marketing's GMV isn't wrong.** It is a different metric and gets its own name (`gmv`, exercise 13). A semantic layer doesn't force one number. It forces **one definition per name**.

## 3. Ratio metrics: never average the averages

```
average of the per-city AOVs: 793.66
AOV from totals (correct):    793.54
```

The semantic layer stores average order value as `sum(net) / sum(orders)`, so every rollup (city → country, day → month) stays correct. A Gold table that stores a pre-computed AOV per city invites someone to average it later. The gap here is small because the made-up cities are similar; exercise 9 builds data where it is large.

## 4. Tools (⚠️ VERIFY current names and features)

| Tool | Notes |
|---|---|
| dbt Semantic Layer (MetricFlow) | Metrics defined in dbt YAML next to models (Ch 17); serves BI tools through APIs |
| Cube | Open-source semantic layer with caching and APIs (SQL, REST, GraphQL) |
| LookML (Looker) | The original "metrics as code" inside a BI tool |
| Databricks metric views, Snowflake semantic views | Semantic definitions inside the platform's catalog |
| AtScale, others | Enterprise semantic layers |

**Where to put it:** close to the data (platform or dbt), not inside one BI tool. Otherwise the second BI tool brings back the problem.

## 5. What it takes beyond the tool

- **An owner per metric** (finance owns net revenue) who approves changes in a pull request.
- **A glossary** in the catalog that links the business term to the metric definition (Ch 20 lesson 05).
- **Tests:** the metric equals a hand-checked number for a fixed day (like the lab's assert). That test runs in CI.
- **A migration plan:** find dashboards that compute revenue themselves (query logs help) and move them over one by one.

## Interview angle
"Two dashboards show different revenue." Explain why: different definitions in different tools. The fix: a semantic layer with one owned definition per metric name, compiled to SQL for every consumer, ratios stored as sum over sum, and tests in CI. Name one tool, but stress that ownership and governance matter more than the tool.

---

**Next:** [10 · Data Contracts](10-data-contracts.md)
