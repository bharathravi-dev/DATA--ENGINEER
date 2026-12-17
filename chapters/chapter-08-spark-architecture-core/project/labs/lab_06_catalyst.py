"""Lab for lesson 06: what Catalyst does to your query, and what Tungsten's codegen looks like.

Prints:
  1. the four plans (parsed, analyzed, optimized, physical) for a query whose filter is written
     AFTER a join and a withColumn: Catalyst moves it down
  2. reading Parquet: PushedFilters and ReadSchema (only the columns used)
  3. a Python UDF in the filter: nothing can be pushed down any more
  4. whole-stage code generation: the *(n) markers
"""
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql.types import BooleanType

from common import ORDER_DDL, RESTAURANTS, WORK, get_spark, make_orders

spark = get_spark("lab06", ui=False)
orders = spark.createDataFrame(make_orders(50_000), ORDER_DDL)
restaurants = spark.createDataFrame([(k, v[0]) for k, v in RESTAURANTS.items()], "restaurant_id INT, name STRING")

print("== 1. Filter written last; where does Catalyst put it? ==")
q = (orders.join(restaurants, "restaurant_id")
     .withColumn("big", F.col("total_amount") > 800)
     .filter(F.col("city") == "Mumbai")
     .select("order_id", "name", "total_amount"))
q.explain(mode="extended")

path = os.path.join(WORK, "lab06_orders.parquet")
shutil.rmtree(path, ignore_errors=True)
orders.write.parquet(path)
print("== 2. Parquet scan: pushed filters and pruned columns ==")
p = spark.read.parquet(path).filter("city = 'Mumbai' AND total_amount > 800").select("order_id", "total_amount")
for line in p._jdf.queryExecution().executedPlan().toString().splitlines():
    if "FileScan" in line:
        for part in ["PushedFilters", "ReadSchema"]:
            i = line.find(part)
            print("    " + line[i:].split("], ")[0] + "]")

print()
print("== 3. Same filter as a Python UDF ==")
is_mumbai = F.udf(lambda c: c == "Mumbai", BooleanType())
u = spark.read.parquet(path).filter(is_mumbai("city")).select("order_id", "total_amount")
for line in u._jdf.queryExecution().executedPlan().toString().splitlines():
    if "FileScan" in line:
        i = line.find("PushedFilters")
        print("    " + line[i:].split("], ")[0] + "]")
    if "BatchEvalPython" in line:
        print("    " + line.strip()[:100])

print()
print("== 4. Whole-stage codegen markers ==")
spark.read.parquet(path).groupBy("city").agg(F.sum("total_amount")).explain()
spark.stop()
