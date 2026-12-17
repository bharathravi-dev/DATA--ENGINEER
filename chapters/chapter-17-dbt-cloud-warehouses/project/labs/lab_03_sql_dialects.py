"""Lab 03: one FoodRun query in the SQL dialects of Snowflake, BigQuery, Redshift, Synapse/Fabric (T-SQL),
Databricks and DuckDB, translated by sqlglot. Moving between warehouses is mostly about these differences:
date functions, QUALIFY support, string/identifier quoting, LIMIT vs TOP, and data types."""
import sqlglot

QUERY = """
SELECT
  restaurant_city AS city,
  DATE_TRUNC('month', ordered_at) AS month,
  COUNT(*) AS orders,
  SUM(amount_rupees) AS revenue,
  ROW_NUMBER() OVER (PARTITION BY DATE_TRUNC('month', ordered_at) ORDER BY SUM(amount_rupees) DESC) AS rnk
FROM marts.fct_orders
WHERE ordered_at >= CURRENT_DATE - INTERVAL '90' DAY
  AND status = 'delivered'
GROUP BY 1, 2
QUALIFY rnk <= 3
ORDER BY month, rnk
LIMIT 50
"""
print("== source (DuckDB dialect) ==")
print(QUERY.strip())
for dialect in ["snowflake", "bigquery", "redshift", "tsql", "databricks"]:
    print(f"\n== {dialect} ==")
    try:
        print(sqlglot.transpile(QUERY, read="duckdb", write=dialect, pretty=True)[0])
    except Exception as e:  # sqlglot raises on features a dialect cannot express
        print("    cannot translate:", e)

print("""
What to notice:
  * QUALIFY: Snowflake, BigQuery, Databricks, DuckDB and Redshift (added 2023, ⚠️ VERIFY) have it; T-SQL does
    not, so sqlglot wraps the query in a subquery that filters on the window column.
  * Read the T-SQL output critically, it is WRONG in three ways: TOP 50 is applied inside the subquery BEFORE the
    rnk <= 3 filter (different result), T-SQL does not allow GROUP BY 1, 2, and INTERVAL '90' DAY is not T-SQL
    (use DATEADD(day, -90, CAST(GETDATE() AS date))). Automatic translation is a starting point, not a migration.
  * BigQuery truncates timestamps with TIMESTAMP_TRUNC(x, MONTH) (DATE_TRUNC is for DATE values).
  * COUNT(*) becomes COUNT_BIG(*) in T-SQL (COUNT returns a 32-bit int there).
  * dbt helps: cross-database macros (dbt.date_trunc, dbt.dateadd, dbt.concat) compile to the right dialect
    for the active adapter, so one project can target several warehouses.""")
