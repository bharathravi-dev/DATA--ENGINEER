-- Lakeflow Spark Declarative Pipeline (formerly Delta Live Tables), Databricks SQL.
-- Deployed by the Asset Bundle in ../databricks.yml. Bronze uses Auto Loader through
-- read_files on a Unity Catalog volume; silver and gold are materialized views.
-- The @check blocks are verified locally by tools/check_sql.py (Spark SQL -> DuckDB).
-- NOT RUN here: needs a Databricks Free Edition workspace.

-- Bronze: incremental, exactly-once file ingestion with schema hints
CREATE OR REFRESH STREAMING TABLE bronze_order_events
COMMENT 'Raw FoodRun order events, one row per JSON line'
AS SELECT *, _metadata.file_path AS source_file
FROM STREAM read_files(
  '${foodrun.landing}/order_events/',
  format => 'json',
  schemaHints => 'restaurant_id INT, rider_id INT, amount DECIMAL(10,2), event_ts TIMESTAMP, placed_ts TIMESTAMP, delivered_ts TIMESTAMP'
);

CREATE OR REFRESH MATERIALIZED VIEW bronze_restaurants
AS SELECT CAST(restaurant_id AS INT) AS restaurant_id, name, city
FROM read_files('${foodrun.landing}/restaurants/', format => 'csv', header => true);

-- @check silver.orders
CREATE OR REFRESH MATERIALIZED VIEW silver_orders (
  CONSTRAINT valid_status EXPECT (status IN ('placed', 'picked_up', 'delivered', 'cancelled')) ON VIOLATION DROP ROW,
  CONSTRAINT positive_amount EXPECT (amount > 0)
)
AS
SELECT order_id, restaurant_id, rider_id, status, amount, placed_ts, delivered_ts,
       CAST(placed_ts AS DATE) AS order_date
FROM bronze_order_events
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_ts DESC, event_id DESC) = 1;

-- @check gold.daily_city
CREATE OR REFRESH MATERIALIZED VIEW gold_daily_city
AS
SELECT s.order_date, r.city,
       COUNT(*) AS orders,
       COUNT_IF(s.status = 'delivered') AS delivered,
       ROUND(SUM(s.amount) FILTER (WHERE s.status = 'delivered'), 2) AS revenue,
       ROUND(AVG(timestampdiff(SECOND, s.placed_ts, s.delivered_ts) / 60.0)
             FILTER (WHERE s.status = 'delivered'), 2) AS avg_delivery_min
FROM silver_orders s
JOIN bronze_restaurants r ON r.restaurant_id = s.restaurant_id
GROUP BY s.order_date, r.city;

-- @check gold.top_restaurants
CREATE OR REFRESH MATERIALIZED VIEW gold_top_restaurants
AS
SELECT r.city, r.restaurant_id, r.name, ROUND(SUM(s.amount), 2) AS revenue,
       ROW_NUMBER() OVER (PARTITION BY r.city ORDER BY SUM(s.amount) DESC, r.restaurant_id) AS rnk
FROM silver_orders s
JOIN bronze_restaurants r ON r.restaurant_id = s.restaurant_id
WHERE s.status = 'delivered'
GROUP BY r.city, r.restaurant_id, r.name
QUALIFY rnk <= 3;
