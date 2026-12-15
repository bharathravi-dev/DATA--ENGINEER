"""Lab for lesson 10: small files, OPTIMIZE, ZORDER + data skipping, and VACUUM.

Prints:
  1. 40 tiny appends -> 40 tiny files; OPTIMIZE packs them together
  2. data skipping: how many files a filter can skip, using the min/max in the log,
     before and after ZORDER BY (customer_id)
  3. VACUUM: the safety check, DRY RUN, a real delete, and time travel breaking after it
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common import ORDER_DDL, fresh_dir, get_spark, human, make_orders, short_error

spark = get_spark("lab10")
path = os.path.join(fresh_dir("lab10"), "orders")
T = "delta.`%s`" % path


def live_files():
    """The add actions of the CURRENT version: path, size and min/max stats from the log."""
    files = {}
    for name in sorted(os.listdir(os.path.join(path, "_delta_log"))):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(path, "_delta_log", name)) as fh:
            for line in fh:
                a = json.loads(line)
                if "add" in a:
                    files[a["add"]["path"]] = a["add"]
                elif "remove" in a:
                    files.pop(a["remove"]["path"], None)
    return list(files.values())


def skip_report(label, customer):
    files = live_files()
    must_read = 0
    for f in files:
        s = json.loads(f["stats"])
        if s["minValues"]["customer_id"] <= customer <= s["maxValues"]["customer_id"]:
            must_read += 1
    print("    %-16s files=%-3d  WHERE customer_id = %d -> must read %d, skip %d"
          % (label, len(files), customer, must_read, len(files) - must_read))


# ------------------------------------------------------------------ 1
print("== 1. Small files, then OPTIMIZE ==")
for i in range(40):  # 40 small batches, like a job that runs every few minutes
    spark.createDataFrame(make_orders(2500, first_id=1 + i * 2500, seed=100 + i), ORDER_DDL) \
        .coalesce(1).write.format("delta").mode("append").save(path)
files = live_files()
print("    after 40 appends : %d files, average %s" % (len(files), human(sum(f["size"] for f in files) / len(files))))
m = spark.sql("OPTIMIZE %s" % T).first()["metrics"]
print("    OPTIMIZE metrics : numFilesRemoved=%s numFilesAdded=%s" % (m["numFilesRemoved"], m["numFilesAdded"]))
files = live_files()
print("    after OPTIMIZE   : %d file(s), average %s" % (len(files), human(sum(f["size"] for f in files) / len(files))))
print("    files still on disk (old ones wait for VACUUM):",
      len([f for f in os.listdir(path) if f.endswith(".parquet")]))

# ------------------------------------------------------------------ 2
print()
print("== 2. Data skipping with min/max stats ==")
# Rewrite into 8 files (rows shuffled at random) so there is something to skip.
spark.read.format("delta").load(path).repartition(8).write.format("delta").mode("overwrite").save(path)
skip_report("random order", 4321)
spark.conf.set("spark.databricks.delta.optimize.maxFileSize", str(400 * 1024))  # small files, for the demo
m = spark.sql("OPTIMIZE %s ZORDER BY (customer_id)" % T).first()["metrics"]
skip_report("after ZORDER", 4321)
for f in sorted(live_files(), key=lambda f: json.loads(f["stats"])["minValues"]["customer_id"]):
    s = json.loads(f["stats"])
    print("      file %s  customer_id %4d .. %4d" % (f["path"][:14], s["minValues"]["customer_id"], s["maxValues"]["customer_id"]))
spark.conf.unset("spark.databricks.delta.optimize.maxFileSize")

# ------------------------------------------------------------------ 3
print()
print("== 3. VACUUM ==")
before = len([f for f in os.listdir(path) if f.endswith(".parquet")])
print("    parquet files on disk:", before, "| used by the current version:", len(live_files()))
try:
    spark.sql("VACUUM %s RETAIN 0 HOURS" % T)
except Exception as e:  # noqa: BLE001
    print("    VACUUM RETAIN 0 HOURS ->", short_error(e, 150))
dry = spark.sql("VACUUM %s DRY RUN" % T).count()
print("    VACUUM DRY RUN (default 7 days) would delete:", dry, "files")
spark.conf.set("spark.databricks.delta.retentionDurationCheck.enabled", "false")  # demo only!
dry0 = spark.sql("VACUUM %s RETAIN 0 HOURS DRY RUN" % T).count()
print("    VACUUM RETAIN 0 HOURS DRY RUN would delete:", dry0, "files")
spark.sql("VACUUM %s RETAIN 0 HOURS" % T)
print("    after VACUUM: parquet files on disk:", len([f for f in os.listdir(path) if f.endswith(".parquet")]))
print("    current version still reads:", spark.read.format("delta").load(path).count(), "rows")
print("    versionAsOf 0, count(*) :", spark.read.format("delta").option("versionAsOf", 0).load(path).count(),
      "rows  <- answered from log stats, no data file opened!")
try:
    spark.read.format("delta").option("versionAsOf", 0).load(path).agg({"total_amount": "sum"}).collect()
    print("    versionAsOf 0, SUM(total_amount): still readable")
except Exception as e:  # noqa: BLE001
    print("    versionAsOf 0, SUM(total_amount) ->", short_error(e, 150))
