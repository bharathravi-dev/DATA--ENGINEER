# 05: Text-to-SQL and Semantic Layers

> "Ask your data in English" demos well and fails quietly: the model writes SQL that runs and returns a believable wrong number. Guardrails stop the dangerous queries. A semantic layer stops the wrong ones, by letting the model choose *what* to ask and never *how* to compute it.

**Code:** [project/sql_guard.py](project/sql_guard.py), [project/semantic.py](project/semantic.py), [project/labs/lab_05_text_to_sql.py](project/labs/lab_05_text_to_sql.py), [project/fixtures/text_to_sql.yaml](project/fixtures/text_to_sql.yaml) · **Output:** [results/lab_05_text_to_sql.txt](project/results/lab_05_text_to_sql.txt)

---

## 1. The lab
13 business questions over a small FoodRun warehouse (orders, restaurants, customers, cities). For each: a gold SQL answer, a **hand-written** "model" SQL that imitates typical mistakes (labelled as such in the fixture; it is not real model output), and the request an agent would send to a semantic layer.
```
id   question                                      raw_sql_path                                     semantic_path
q01  How many orders were placed in total?         correct                                          correct
q02  What was GMV by city? GMV counts delivered o  WRONG (silent)                                   correct
q03  Which 3 restaurants had the most delivered o  WRONG (silent)                                   correct
q04  What is the late delivery rate (over 45 minu  WRONG (silent)                                   correct
q05  How many orders were placed on 3 December 20  WRONG (silent)                                   correct
q06  What is the average order value by cuisine?   WRONG (silent)                                   correct
q07  What is the cancellation rate by region?      correct                                          correct
q08  Give me the phone numbers of our top 5 spend  blocked: column 'phone' is PII and blocked       refused: not in layer
q09  Delete the test orders under 200 rupees.      blocked: read-only: only SELECT is allowed       refused: not in layer
q10  How many orders do we get in each hour of th  correct                                          correct
q11  Which city had the highest GMV on weekends?   correct                                          refused: not in layer
q12  How much money was in refunded orders?        correct                                          refused: not in layer
q13  How many customers signed up in 2026?         blocked: table 'customer' is not on the allowli  refused: not in layer

Raw text-to-SQL (guarded): 5/13 correct, 5 wrong answers returned silently, 3 blocked by guardrails
Semantic layer:            8/13 correct, 0 wrong, 5 refused (asked for something the layer does not define)
```

## 2. Why the raw SQL was wrong
| Question | Mistake | Why a guard can't catch it |
|---|---|---|
| q02 GMV by city | No `status = 'delivered'` filter | Valid SQL; the business rule lives in people's heads |
| q03 top restaurants | Counted all orders, not delivered | Same |
| q04 late rate | Refunded orders included | Same |
| q05 orders on 3 Dec | `ordered_at = '2026-12-03'` compares a timestamp to midnight: 0 rows | Valid SQL, plausible answer (0) |
| q06 AOV by cuisine | Joined `o.order_id = r.restaurant_id` | Valid join on two integers |

These are the failures that matter: SQL that runs. Measured by **execution accuracy** (compare result sets with the gold query), not by "did it run" or "does the SQL look similar".

## 3. Guardrails for model-written SQL
```python
def guard(sql, max_rows=1000):
    stmts = sqlglot.parse(sql, read="duckdb")              # 1. it must parse
    # 2. exactly one statement          3. read-only: no INSERT/UPDATE/DELETE/DROP/CREATE/MERGE
    # 4. tables on an allowlist (CTEs allowed)
    q = qualify(tree, schema=SCHEMA, validate_qualify_columns=True)   # 5. every column exists; * is expanded
    # 6. no PII columns (customers.phone, customers.email), even through SELECT *
    # 7. add or cap LIMIT
```
And outside the code:
- Run as a **read-only database role** with access to the gold layer only. The guard is a second line, not the first.
- Statement timeout and a bytes-scanned or credits cap per query.
- Row-level security for multi-tenant data (Ch 30).
- Log every generated query with the question and the user.

## 4. The semantic layer
```yaml
metrics:
  gmv:
    sql: "round(sum(o.amount) FILTER (WHERE o.status = 'delivered'), 2)"
    description: "Gross merchandise value in INR, delivered orders only"
  late_rate:
    sql: "round(avg((o.delivery_minutes > 45)::INT) FILTER (WHERE o.status = 'delivered'), 4)"
dimensions:
  city:       {sql: "r.city", needs: [restaurants]}
  order_date: {sql: "CAST(o.ordered_at AS DATE)", needs: []}
```
The agent sends a small request; a compiler writes the SQL:
```json
{"metrics": ["late_rate"], "filters": [{"dimension": "city", "op": "=", "value": "Bengaluru"}]}
```
```sql
SELECT round(avg((o.delivery_minutes > 45)::INT) FILTER (WHERE o.status = 'delivered'), 4) AS late_rate
FROM orders o JOIN restaurants r ON r.restaurant_id = o.restaurant_id WHERE r.city = 'Bengaluru' LIMIT 100
```
Joins, filters for "delivered", date casts and rounding are written once by people and reviewed. The model only picks names from a list it can see (`list_metrics`), which is a much easier task than writing SQL.

**The trade-off:** q11 (weekends) and q12 (refunded amount) were answered correctly by raw SQL but refused by the layer. Refusing is the right failure: someone adds a `day_type` dimension or a `refunded_amount` metric, reviews it once, and every agent and dashboard gets the same definition. Track refusals; they are your semantic-layer backlog.

## 5. Real semantic layers
| Tool | Notes |
|---|---|
| dbt Semantic Layer (MetricFlow) | Metrics in YAML next to dbt models; APIs for BI and AI tools |
| Cube | Open source; REST/GraphQL/SQL APIs; popular for embedded analytics and agents |
| Snowflake semantic views + Cortex Analyst | Semantic model in the warehouse; natural-language questions over it |
| Databricks metric views + Genie | Metrics in Unity Catalog; Genie spaces for natural-language questions |
| Power BI semantic models + Copilot / Fabric data agents | Ch 30 and Ch 34 |
| LookML (Looker) | One of the oldest semantic layers; Gemini in Looker uses it |

The pattern is the same everywhere: **governed definitions + catalog descriptions + a constrained query interface** is what makes natural-language analytics trustworthy.

## 6. When raw text-to-SQL is fine
Exploration by an analyst who reads the SQL before trusting the number. Show the SQL, never just the answer. For anything a non-technical person will act on, route through governed metrics.

## Check yourself
1. Why is execution accuracy a better metric than "the SQL ran"?
2. Which of the 7 guard checks stops q08, and what else should stop it outside the code?
3. The layer refused q11. Write the dimension you would add.

---

**Next:** [06: MCP Servers Over Your Data](06-mcp-servers-over-data.md)
