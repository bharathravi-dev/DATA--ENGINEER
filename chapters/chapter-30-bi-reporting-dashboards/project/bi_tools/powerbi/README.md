# Power BI over the FoodRun Gold layer (lesson 05)

⚠️ NOT RUN here: Power BI Desktop is Windows-only. Steps to reproduce on a Windows laptop:

1. Export Gold to Parquet: `python -c "import duckdb; c=duckdb.connect('gold/foodrun_gold.duckdb'); [c.execute(f\"COPY {t} TO 'gold/{t}.parquet'\") for t in ['dim_date','dim_user','dim_restaurant','fct_orders','fct_sessions']]"`
2. Power BI Desktop → Get data → Parquet, load the five tables (**Import** mode).
3. Model view: relationships `fct_orders[date_key] → dim_date[date_key]`, `fct_orders[restaurant_key] → dim_restaurant[restaurant_key]`, `fct_orders[user_key] → dim_user[user_key]` (many-to-one, single direction). Mark `dim_date` as the date table.
4. Create the measures from `labs/lab_05_dax_equivalents.py` (the DAX column). Put them in a "_Measures" table.
5. Build the page: cards (Net Revenue, AOV), a line chart (date × Net Revenue), a bar (cuisine × Net Revenue), a slicer on city.
6. Check: filter city = Pune and date = 2026-11-12. The cards should match the SQL results in `results/labs/lab_05_dax_equivalents.txt`.
7. Modeling → Manage roles → `Pune managers`: `[city] = "Pune"` on `dim_restaurant`. "View as" the role to test it.
8. Publish to a workspace; set scheduled refresh (needs a gateway for on-prem sources) or incremental refresh on `fct_orders` by `order_ts`.
