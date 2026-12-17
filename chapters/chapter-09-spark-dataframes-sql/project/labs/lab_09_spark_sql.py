"""Lab for lesson 09: temp views, global temp views, and mixing SQL with the DataFrame API."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window
from pyspark.sql.types import *  # noqa: F401,F403

from common import *  # noqa: F401,F403

spark = get_spark("lab10")
orders, customers, restaurants = frames(spark)
orders.createOrReplaceTempView("orders")
restaurants.createOrReplaceTempView("restaurants")

print("== 1. SQL on a temp view (top restaurant per city) ==")
top = spark.sql("""
    SELECT city, name, revenue, rnk FROM (
        SELECT r.city, r.name, ROUND(SUM(o.total_amount)) AS revenue,
               RANK() OVER (PARTITION BY r.city ORDER BY SUM(o.total_amount) DESC) AS rnk
        FROM orders o JOIN restaurants r USING (restaurant_id)
        WHERE o.status = 'DELIVERED'
        GROUP BY r.city, r.name
    ) WHERE rnk = 1
    ORDER BY revenue DESC""")
top.show()

print("== 2. SQL result is a DataFrame; DataFrame becomes a view ==")
big = top.filter(F.col("revenue") > 1_000_000)
big.createOrReplaceTempView("big_restaurants")
spark.sql("SELECT count(*) AS n FROM big_restaurants").show()
print("    spark.sql(...) and spark.table(...) return:", type(spark.table("orders")).__name__)

print("== 3. Same plan either way ==")
sql_plan = spark.sql("SELECT status, count(*) FROM orders GROUP BY status")._jdf.queryExecution().optimizedPlan().toString()
df_plan = orders.groupBy("status").count()._jdf.queryExecution().optimizedPlan().toString()
print("    optimized plans identical (ignoring ids/aliases)?",
      [l.split("#")[0].strip()[:30] for l in sql_plan.splitlines()] == [l.split("#")[0].strip()[:30] for l in df_plan.splitlines()])

print()
print("== 4. Temp view vs global temp view ==")
orders.createOrReplaceGlobalTempView("g_orders")
other = spark.newSession()
print("    new session sees temp view 'orders'?          ", "orders" in [t.name for t in other.catalog.listTables()])
print("    new session sees global_temp.g_orders? count =", other.sql("SELECT count(*) FROM global_temp.g_orders").first()[0])
print("    catalog tables in this session:", sorted(t.name for t in spark.catalog.listTables()))

print()
print("== 5. Parameterized SQL (safe from SQL injection) ==")
spark.sql("SELECT count(*) AS n FROM orders WHERE total_amount > :min_amt AND status = :st",
          args={"min_amt": 800, "st": "DELIVERED"}).show()
spark.stop()
