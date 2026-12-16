# Run Apache Superset locally over the FoodRun Gold layer (lesson 07)

⚠️ NOT RUN in this course's test run (the image is several GB). Steps from the Superset docs:

```bash
git clone --depth=1 https://github.com/apache/superset.git
cd superset
docker compose -f docker-compose-image-tag.yml up      # then open http://localhost:8088 (admin / admin)
```

Connect the Gold layer:
1. Settings → Database Connections → + Database → choose **DuckDB** (or **PostgreSQL** if you loaded Gold there).
   DuckDB URI: `duckdb:////app/data/foodrun_gold.duckdb` (mount `project/gold/` into the container at `/app/data`).
2. Datasets → + Dataset → `fct_orders`. Add **metrics** on the dataset, copying the definitions from `metrics/metrics.yml`:
   `net_revenue = SUM(CASE WHEN status = 'delivered' THEN amount END)`.
3. Charts → Big Number with Trendline (net revenue), Line (daily), Bar (cuisine). Add them to a dashboard.
4. Add a **native filter** on `city`, and a **row level security** rule (Security → Row Level Security) such as `city = 'Pune'` for a "Pune managers" role.

Metabase is the lighter alternative: `docker run -d -p 3000:3000 metabase/metabase`, then add the database and build "questions".
