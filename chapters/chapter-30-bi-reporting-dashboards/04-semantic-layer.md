# 04: The Semantic Layer: Define a Metric Once

> A semantic layer sits between tables and tools. It knows the joins, the metric formulas and the security rules, and it writes the SQL. With one, "net revenue" means the same thing in the dashboard, the Excel report, the notebook and the AI assistant. Without one, every report reimplements the logic and they drift apart.

**Code:** [project/metrics/metrics.yml](project/metrics/metrics.yml) defines 14 metrics and 8 dimensions. [project/metrics/semantic.py](project/metrics/semantic.py) (about 150 lines) compiles requests into SQL. Ch 25 lesson 09 covers semantic layers at the architecture level. This lesson builds one.

---

## 1. The definition file
```yaml
metrics:
  net_revenue:
    description: Revenue FoodRun keeps. Delivered orders only; cancelled and refunded excluded.
    entity: orders          # which fact table
    agg: sum
    expr: amount
    filter: "status = 'delivered'"
  delivered_orders: {entity: orders, agg: count, filter: "status = 'delivered'"}
  aov:
    description: Average order value = net revenue / delivered orders.
    ratio: [net_revenue, delivered_orders]     # computed AFTER aggregation
dimensions:
  city:     {expr: dim_restaurant.city, join: restaurant, entities: [orders]}
  platform: {expr: fct_sessions.platform, entities: [sessions]}
```

## 2. Asking for metrics
```python
from semantic import Layer
layer = Layer()
layer.query(["net_revenue", "aov", "cancellation_rate"], by=["city"])
#         city  net_revenue       aov  cancellation_rate
#    Bengaluru    277918.75  522.4037             0.0604
#      Chennai    249978.89  516.4853             0.0538
#    Hyderabad    285773.94  530.1928             0.0349
#         Pune    234945.35  500.9496             0.0496
```
The compiled SQL for `["net_revenue", "aov", "conversion_rate"]` by `week`:
```sql
WITH e0 AS (
  SELECT dim_date.week_start AS week,
         COALESCE(SUM(amount) FILTER (WHERE status = 'delivered'), 0) AS net_revenue,
         COUNT(*) FILTER (WHERE status = 'delivered') AS delivered_orders
  FROM fct_orders JOIN dim_date USING (date_key) GROUP BY 1),
e1 AS (
  SELECT dim_date.week_start AS week, COUNT(*) FILTER (WHERE ordered) AS ordering_sessions, COUNT(*) AS sessions
  FROM fct_sessions JOIN dim_date USING (date_key) GROUP BY 1)
SELECT week, net_revenue,
       ROUND(CAST(net_revenue AS DOUBLE) / NULLIF(delivered_orders, 0), 4) AS aov,
       ROUND(CAST(ordering_sessions AS DOUBLE) / NULLIF(sessions, 0), 4) AS conversion_rate
FROM e0 FULL JOIN e1 USING (week) ORDER BY week
```

## 3. What the compiler gets right (and hand-written SQL often doesn't)
| Problem | How the layer handles it |
|---|---|
| Ratios averaged instead of recomputed | Ratio metrics are computed from summed parts after aggregation |
| Metrics from two facts in one query (fan-out: joining orders to sessions multiplies rows) | Each fact is aggregated separately to the requested grain, then joined on the dimensions |
| A dimension that doesn't belong to a fact (`platform` for orders) | Rejected with an error, not silently wrong |
| No rows means NULL revenue | `COALESCE(SUM(...), 0)` for sums |
| Division by zero | `NULLIF(den, 0)` |
| SQL injection in filter values | Values are quoted and escaped (a test tries `Pune' OR '1'='1`) |
| Row-level security | The app intersects filters with the viewer's allowed values before compiling (lesson 12) |

**Fan-out** is the bug worth naming in interviews: joining `fct_orders` to `fct_sessions` on user produces one row per order × session, so revenue gets multiplied. Aggregating each fact first ("drill across") avoids it.

## 4. Real semantic layers
| Product | Where definitions live | Queried by |
|---|---|---|
| **dbt Semantic Layer (MetricFlow)** | YAML in the dbt project | BI tools via JDBC/GraphQL APIs, Python |
| **Cube** | YAML/JS models | SQL API, REST, GraphQL; any BI tool |
| **LookML** (Looker) | `.lkml` files in Git | Looker, Looker Studio, Connected Sheets |
| **Power BI semantic model** | DAX measures in the model (`.pbip` / TMDL files in Git) | Power BI, Excel, Fabric |
| **Unity Catalog metric views** (Databricks) | YAML registered in the catalog | Databricks SQL, AI/BI dashboards, Genie, BI tools |
| **Snowflake semantic views** | Objects in the database | Cortex Analyst, Snowsight, BI tools |

They differ in syntax, not in idea: entities, dimensions, measures/metrics, joins, security. `metrics.yml` here maps almost one to one onto MetricFlow's format.

## 5. Semantic layers and AI
Text-to-SQL assistants (Genie, Cortex Analyst, Copilot) are much more accurate over a semantic layer than over raw tables: the layer tells them what "revenue" means and how to join. That's why vendors added "metrics" and "semantic views" in 2025–2026. Ch 36 picks this up.

## 6. Operating a semantic layer
- Definitions live in **Git**, changed by pull request with a reviewer from the metric's owner.
- **Tests:** each metric compared with a hand-written SQL (as in `tests/test_semantic.py`), run in CI.
- **Versioning:** a definition change is announced, and history is backfilled or a dated note is shown.
- **Documentation:** generated from the descriptions (`layer.describe()` makes a Markdown table).

## Check yourself
1. What is fan-out and how does the layer avoid it?
2. Why is `aov` declared as a ratio of two metrics, not as `AVG(amount)`?
3. Name three products that implement a semantic layer.

---

**Next:** [05: Power BI for Data Engineers](05-power-bi-for-data-engineers.md)
