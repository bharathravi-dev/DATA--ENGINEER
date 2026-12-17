"""Lab for lessons 01-02: create DataFrames, define schemas, select / withColumn / filter."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window
from pyspark.sql.types import *  # noqa: F401,F403

from common import *  # noqa: F401,F403

spark = get_spark("lab01")

print("== 1. Three ways to define a schema ==")
rows = [(1, "Asha", 250.0), (2, "Ravi", None)]
df_infer = spark.createDataFrame(rows, ["id", "name", "amount"])
df_ddl = spark.createDataFrame(rows, "id INT, name STRING, amount DOUBLE")
df_struct = spark.createDataFrame(rows, StructType([
    StructField("id", IntegerType(), False),
    StructField("name", StringType(), True),
    StructField("amount", DoubleType(), True)]))
for label, d in [("inferred", df_infer), ("DDL string", df_ddl), ("StructType", df_struct)]:
    print("    %-11s" % label, d.schema.simpleString(), "| id nullable:", d.schema["id"].nullable)

orders, customers, restaurants = frames(spark)
print()
print("== 2. The orders DataFrame ==")
orders.printSchema()
print("    rows:", orders.count(), "| columns:", len(orders.columns))
orders.show(3, truncate=False)

print("== 3. select, withColumn, filter, drop, alias ==")
out = (orders
       .filter((F.col("status") == "DELIVERED") & (F.col("total_amount") >= 500))
       .withColumn("gst", F.round(F.col("total_amount") * 0.05, 2))
       .withColumn("order_date", F.to_date("order_ts"))
       .withColumn("size", F.when(F.col("items") >= 4, "large").when(F.col("items") >= 2, "medium").otherwise("small"))
       .select("order_id", "order_date", F.col("total_amount").alias("amount"), "gst", "size")
       .orderBy("order_id"))
out.show(5)
print("    delivered orders >= 500:", out.count())
print("    basket size mix (by item count):", {r["size"]: r["count"] for r in out.groupBy("size").count().collect()})

print()
print("== 4. Column expressions are objects; selectExpr takes SQL ==")
orders.selectExpr("order_id", "total_amount * 1.05 AS with_tax", "upper(status) AS s").show(2)
spark.stop()
