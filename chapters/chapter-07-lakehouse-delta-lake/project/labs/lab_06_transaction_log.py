"""Lab for lesson 06: open the _delta_log folder and read it like a diary.

Prints:
  1. the files in _delta_log after 3 commits
  2. the actions inside each commit file (add / remove / metaData / ...)
  3. a checkpoint appearing at version 10
  4. two writers changing the same rows at the same time: one wins, one fails
"""
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql.types import StringType

from common import ORDER_DDL, fresh_dir, get_spark, make_orders, short_error

spark = get_spark("lab06")
base = fresh_dir("lab06")
path = os.path.join(base, "orders")
log = os.path.join(path, "_delta_log")


def log_files():
    return sorted(f for f in os.listdir(log) if not f.startswith("."))


def show_commit(version):
    """Print one line per action in a commit file."""
    name = os.path.join(log, "%020d.json" % version)
    with open(name) as fh:
        for line in fh:
            action = json.loads(line)
            kind = list(action)[0]
            body = action[kind]
            if kind == "commitInfo":
                print("      commitInfo : operation=%s" % body.get("operation"))
            elif kind == "protocol":
                print("      protocol   : minReader=%s minWriter=%s" % (body["minReaderVersion"], body["minWriterVersion"]))
            elif kind == "metaData":
                cols = [f["name"] for f in json.loads(body["schemaString"])["fields"]]
                print("      metaData   : %d columns (%s ...)" % (len(cols), ", ".join(cols[:3])))
            elif kind == "add":
                stats = json.loads(body.get("stats") or "{}")
                print("      add        : %s  rows=%s  %s bytes" % (body["path"][:22] + "...", stats.get("numRecords"), body["size"]))
            elif kind == "remove":
                print("      remove     : %s  dataChange=%s" % (body["path"][:22] + "...", body.get("dataChange")))
            else:
                print("      %-10s : %s" % (kind, str(body)[:60]))


# -------------------------------------------------------------- 1 + 2
print("== 1. Three commits: write, append, delete ==")
orders = spark.createDataFrame(make_orders(1000), ORDER_DDL)
orders.repartition(2).write.format("delta").save(path)                       # version 0
more = spark.createDataFrame(make_orders(200, first_id=1001, seed=8), ORDER_DDL)
more.coalesce(1).write.format("delta").mode("append").save(path)             # version 1
spark.sql("DELETE FROM delta.`%s` WHERE city = 'Chennai'" % path)            # version 2
print("    _delta_log now holds:")
for f in log_files():
    print("     ", f)

print()
print("== 2. What is inside each commit file ==")
for v in range(3):
    print("    version %d:" % v)
    show_commit(v)
print("    rows now:", spark.read.format("delta").load(path).count())
print("    parquet files on disk:", len([f for f in os.listdir(path) if f.endswith(".parquet")]),
      "| files the log uses:", len(spark.read.format("delta").load(path).inputFiles()))

# -------------------------------------------------------------- 3
print()
print("== 3. Keep appending until version 10: a checkpoint appears ==")
for v in range(3, 11):
    spark.createDataFrame(make_orders(10, first_id=v * 10000, seed=v), ORDER_DDL) \
        .coalesce(1).write.format("delta").mode("append").save(path)
for f in log_files():
    if "checkpoint" in f:
        print("     ", f)
with open(os.path.join(log, "_last_checkpoint")) as fh:
    print("    _last_checkpoint says:", fh.read().strip()[:90])
ck = spark.read.parquet(os.path.join(log, "%020d.checkpoint.parquet" % 10))
print("    rows in the checkpoint file, by action type:")
for kind in ["protocol", "metaData", "add", "remove"]:
    if kind in ck.columns:
        print("      %-9s %d" % (kind, ck.where(F.col(kind).isNotNull()).count()))

# -------------------------------------------------------------- 4
print()
print("== 4. Two writers at the same time on the same rows ==")
cpath = os.path.join(base, "conflict")
orders.coalesce(1).write.format("delta").save(cpath)


@F.udf(StringType())
def slow_status(order_id, status):
    # Makes writer A slow, so writer B can commit in the middle of it.
    if order_id == 1:
        time.sleep(6)
    return "REFUNDED" if status == "CANCELLED" else status


results = {}


def writer_a():
    try:
        spark.read.format("delta").load(cpath)  # noqa: B018  (just to warm up)
        from delta.tables import DeltaTable

        DeltaTable.forPath(spark, cpath).update(
            condition=F.col("status") == "CANCELLED",
            set={"status": slow_status(F.col("order_id"), F.col("status"))},
        )
        results["A (slow UPDATE)"] = "committed"
    except Exception as e:  # noqa: BLE001
        results["A (slow UPDATE)"] = "FAILED " + short_error(e, 150)


def writer_b():
    time.sleep(2)
    try:
        spark.sql("DELETE FROM delta.`%s` WHERE status = 'CANCELLED'" % cpath)
        results["B (quick DELETE)"] = "committed"
    except Exception as e:  # noqa: BLE001
        results["B (quick DELETE)"] = "FAILED " + short_error(e, 150)


ta, tb = threading.Thread(target=writer_a), threading.Thread(target=writer_b)
ta.start(); tb.start(); ta.join(); tb.join()
for who in sorted(results, reverse=True):
    print("    %-17s: %s" % (who, results[who]))
for r in spark.sql("DESCRIBE HISTORY delta.`%s`" % cpath).orderBy("version").collect():
    print("    v%d %s" % (r["version"], r["operation"]))
