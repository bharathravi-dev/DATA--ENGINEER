"""Write 1,000,000 FoodRun orders for 2026-03-01 to work/orders_1m.parquet (8 files). Run once."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import ORDER_DDL, WORK, get_spark, make_orders

spark = get_spark("make_data", ui=False)
path = os.path.join(WORK, "orders_1m.parquet")
spark.createDataFrame(make_orders(1_000_000), ORDER_DDL).repartition(8).write.mode("overwrite").parquet(path)
files = [f for f in os.listdir(path) if f.endswith(".parquet")]
size = sum(os.path.getsize(os.path.join(path, f)) for f in files)
print("    wrote %s: %d files, %.1f MB" % (os.path.relpath(path), len(files), size / 1e6))
spark.stop()
