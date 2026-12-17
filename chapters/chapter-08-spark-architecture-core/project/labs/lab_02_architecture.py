"""Lab for lessons 02-03: who is who in a running Spark application.

Prints:
  1. the SparkSession, its SparkContext, master URL, default parallelism
  2. the executors Spark reports (in local mode: one 'driver' that also runs tasks)
  3. two SparkSessions sharing ONE SparkContext (separate temp views and SQL conf)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import get_spark, ui_api

spark = get_spark("lab02", cores=4)
sc = spark.sparkContext

print("== 1. Session and context ==")
print("    spark.version          :", spark.version)
print("    master                 :", sc.master, "  (local[4] = 4 worker threads in this one JVM)")
print("    app name / id          :", sc.appName, "/", sc.applicationId)
print("    defaultParallelism     :", sc.defaultParallelism)
print("    spark.sql.shuffle.partitions:", spark.conf.get("spark.sql.shuffle.partitions"))
print("    Spark UI               :", sc.uiWebUrl)

print()
print("== 2. Executors (from the monitoring API) ==")
for e in ui_api(spark, "executors"):
    print("    id=%-7s cores=%d  maxMemory=%.0f MB  activeTasks=%d" % (
        e["id"], e["totalCores"], e["maxMemory"] / 1024 / 1024, e["activeTasks"]))
print("    (on a real cluster you would see 'driver' plus one row per executor)")

print()
print("== 3. Two sessions, one context ==")
s2 = spark.newSession()
spark.range(3).createOrReplaceTempView("nums")
s2.conf.set("spark.sql.shuffle.partitions", "3")
print("    same SparkContext?     :", s2.sparkContext is sc)
print("    'nums' visible in s1?  :", "nums" in [t.name for t in spark.catalog.listTables()])
print("    'nums' visible in s2?  :", "nums" in [t.name for t in s2.catalog.listTables()])
print("    shuffle.partitions s1/s2:", spark.conf.get("spark.sql.shuffle.partitions"), "/",
      s2.conf.get("spark.sql.shuffle.partitions"))
spark.stop()
