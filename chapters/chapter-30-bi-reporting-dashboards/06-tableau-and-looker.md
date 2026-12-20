# 06: Tableau and Looker for Data Engineers

> Tableau and Looker represent two different philosophies. Tableau is visual-first: an analyst drags fields and the tool writes the queries. Looker is model-first: engineers define a semantic model in code (LookML), and everyone explores inside it. You'll meet both. Here's what a data engineer needs from each.

**Code:** [project/bi_tools/looker/](project/bi_tools/looker/) has a LookML model and view for the FoodRun star schema, with an access filter for row-level security. ⚠️ NOT RUN: it needs a Looker instance.

---

## 1. Tableau
| Concept | What it is | DE angle |
|---|---|---|
| **Live vs Extract** | Live queries the source; an extract copies data into Tableau's Hyper engine | Extract for speed and to protect the warehouse; live for freshness. Incremental extract refresh on a date or ID column |
| **Relationships vs joins** | Relationships (the "noodle") join at query time at the right grain for each viz; physical joins flatten first | Relationships avoid fan-out between facts, the same idea as lesson 04 |
| **Published data sources** | A shared, certified connection + calculations on Tableau Server/Cloud | The Tableau version of a semantic layer: build one per subject, certify it |
| **Calculated fields** | Row-level formulas | Push heavy ones upstream |
| **LOD expressions** | `{FIXED [city] : SUM([amount])}` computes at a set grain regardless of the view | Like a window or a pre-aggregated subquery. `FIXED`, `INCLUDE`, `EXCLUDE` |
| **Table calculations** | Running totals, ranks and % of total, computed on the result | Like SQL window functions over the viz's result |
| **Row-level security** | User filters, entitlement tables joined to data, or virtual connections with data policies | Keep an entitlement table (user, allowed_city) in the warehouse |
| **Tableau Prep** | Visual data prep flows | Fine for analysts; production ETL belongs in your pipelines |

**LOD example.** "Each customer's first order month, then revenue by that cohort":
```
{FIXED [user_id] : MIN(DATETRUNC('month', [order_ts]))}
```
SQL twin: `MIN(date_trunc('month', order_ts)) OVER (PARTITION BY user_id)`.

**Performance:** use extracts with only the needed columns, filter early (context filters and extract filters), avoid huge text marks, and check the *Performance Recording*.

## 2. Looker and LookML
```lkml
view: fct_orders {
  sql_table_name: gold.fct_orders ;;
  dimension: status { type: string  sql: ${TABLE}.status ;; }
  measure: net_revenue {
    type: sum  sql: ${TABLE}.amount ;;  filters: [status: "delivered"]
  }
  measure: aov { type: number  sql: ${net_revenue} / NULLIF(${delivered_orders}, 0) ;; }
}
explore: fct_orders {
  join: dim_restaurant { sql_on: ${fct_orders.restaurant_key} = ${dim_restaurant.restaurant_key} ;;
                         relationship: many_to_one }
  access_filter: { field: dim_restaurant.city  user_attribute: allowed_cities }
}
```
| Concept | What it is |
|---|---|
| View | One table (or derived table) with dimensions and measures |
| Explore | A starting view plus joins; what users query |
| `relationship:` | Lets Looker compute **symmetric aggregates**, so measures stay correct through one-to-many joins (fan-out protection) |
| Derived tables / **PDTs** | SQL or native queries materialised by Looker on a schedule or trigger |
| **Aggregate awareness** | Looker routes queries to a smaller aggregate table when possible |
| `access_filter`, user attributes | Row-level security |
| Git integration | Every change via branch and pull request; LookML validator and content validator in CI |

**Why engineers like Looker:** it's code. Definitions are reviewed, versioned and tested like any other code. The trade-off: someone has to maintain LookML, and every new field needs a model change.

## 3. Choosing (and what you'd say in an interview)
| Situation | Likely choice |
|---|---|
| Microsoft shop, Excel-heavy business users, Fabric | Power BI |
| Analysts who want to explore freely, polished visuals, Salesforce | Tableau |
| Engineering-led, governed metrics in Git, GCP/BigQuery | Looker |
| Already on Databricks or Snowflake, want no extra tool | Databricks AI/BI or Snowflake's built-in options |
| Startup or internal tools, no licence budget | Superset or Metabase |
| Customer-facing analytics inside your product | Embedded (lesson 12): Power BI Embedded, Looker embed, QuickSight, Superset, or a custom app |

Whatever the tool: **the model and metric definitions come from your layer, not from the BI tool's private calculations.** If you can, generate the tool's measures from `metrics.yml` (dbt's semantic layer integrations do this) so that there's still one definition.

## Check yourself
1. What problem do Tableau relationships and Looker's `relationship:` parameter both solve?
2. Write a Tableau LOD for "revenue per city regardless of the cuisine filter".
3. Why do engineering teams often prefer Looker?

---

**Next:** [07: Open-Source, Code-First and Platform-Native BI](07-open-source-and-platform-bi.md)
