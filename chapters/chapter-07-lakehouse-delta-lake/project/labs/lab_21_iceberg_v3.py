"""Lab for lesson 21: what is new in Apache Iceberg format v3.

Prints:
  1. the same DELETE on a v2 table and a v3 table: v2 writes a Parquet position-delete
     file, v3 writes a deletion vector inside a small Puffin file
  2. row lineage (v3): every row gets a stable _row_id, and _last_updated_sequence_number
     tells you WHEN it last changed -> an incremental "what changed since?" query
  3. the VARIANT type (v3): semi-structured JSON stored as one column, read with variant_get
  4. default values (v3): the spec allows them, but Spark cannot set them yet
  5. upgrading a v2 table to v3 in place, and why there is no way back
  6. what metadata.json says after the upgrade

Needs Spark 4.0 + the Iceberg runtime jar (downloaded the first time, about 45 MB) and Java 17.
PyIceberg is not used here: PyIceberg 0.10 can read v3 tables but cannot write them yet.
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# A system-wide SPARK_HOME (e.g. Homebrew's Spark) would load ITS jars instead of the
# pip pyspark ones, and the Iceberg jar then fails with IncompatibleClassChangeError.
os.environ.pop("SPARK_HOME", None)

from pyspark.sql import SparkSession

from common import WORK, fresh_dir, short_error

ICEBERG = "org.apache.iceberg:iceberg-spark-runtime-4.0_2.13:1.10.1"
root = fresh_dir("lab21")
warehouse = os.path.join(root, "warehouse")

spark = (
    SparkSession.builder.appName("lab21").master("local[2]")
    .config("spark.jars.packages", ICEBERG)
    .config("spark.sql.extensions", "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions")
    # A catalog called "lake" that keeps its tables as plain folders (a "hadoop" catalog).
    # In real life this would be a REST catalog: Polaris, Unity Catalog, Glue, Snowflake Open Catalog...
    .config("spark.sql.catalog.lake", "org.apache.iceberg.spark.SparkCatalog")
    .config("spark.sql.catalog.lake.type", "hadoop")
    .config("spark.sql.catalog.lake.warehouse", warehouse)
    .config("spark.sql.shuffle.partitions", "4")
    .config("spark.ui.enabled", "false")
    .config("spark.ui.showConsoleProgress", "false")
    .config("spark.sql.session.timeZone", "UTC")
    .config("spark.driver.extraJavaOptions", "-Dderby.system.home=" + os.path.join(WORK, "derby"))
    .getOrCreate()
)
spark.sparkContext.setLogLevel("OFF")   # the expected errors below would also be logged
spark.sql("CREATE NAMESPACE IF NOT EXISTS lake.foodrun")

MOR = "'write.delete.mode'='merge-on-read', 'write.update.mode'='merge-on-read'"
ROWS = "(1, 'Bengaluru', 250.0), (2, 'Chennai', 180.0), (3, 'Pune', 320.0), (4, 'Hyderabad', 90.0)"


def table_dir(name):
    return os.path.join(warehouse, "foodrun", name)


def files(name, folder):
    path = os.path.join(table_dir(name), folder)
    return sorted(os.listdir(path)) if os.path.isdir(path) else []


def latest_metadata(name):
    paths = sorted(glob.glob(os.path.join(table_dir(name), "metadata", "v*.metadata.json")),
                   key=lambda p: int(os.path.basename(p)[1:].split(".")[0]))
    with open(paths[-1]) as f:
        return json.load(f)


def why(exc, limit=120):
    """The real reason behind an error. Py4J errors start with a useless
    'An error occurred while calling o50.sql.' line: skip it and take the Java message."""
    for line in str(exc).splitlines():
        line = line.strip().lstrip(":").strip()
        if not line or line.startswith("An error occurred") or line.startswith("at "):
            continue
        if line.startswith("- "):        # Iceberg lists the reasons on the next line
            continue
        for prefix in ("java.lang.IllegalStateException: ", "java.lang.IllegalArgumentException: ",
                       "org.apache.spark.SparkException: "):
            line = line.replace(prefix, "")
        if line.endswith(":"):           # e.g. "Invalid schema for v2:" -> add the reason under it
            reasons = [l.strip()[2:] for l in str(exc).splitlines() if l.strip().startswith("- ")]
            line = line + " " + "; ".join(reasons)
        return short_error(line, limit) if "[" in line else line[:limit]
    return short_error(exc, limit)


def delete_files(name):
    return spark.sql("SELECT content, file_format, record_count FROM lake.foodrun.%s.delete_files" % name).collect()


# ------------------------------------------------------------------ 1
print("== 1. The same DELETE on a v2 table and a v3 table ==")
for v in (2, 3):
    t = "orders_v%d" % v
    spark.sql("CREATE TABLE lake.foodrun.%s (order_id BIGINT, city STRING, amount DOUBLE) USING iceberg "
              "TBLPROPERTIES ('format-version'='%d', %s)" % (t, v, MOR))
    spark.sql("INSERT INTO lake.foodrun.%s VALUES %s" % (t, ROWS))
    spark.sql("DELETE FROM lake.foodrun.%s WHERE order_id = 4" % t)
    print("  format v%d:" % v)
    for r in delete_files(t):
        kind = {1: "position deletes", 2: "equality deletes"}[r["content"]]
        print("    delete file: %-16s format=%-8s rows marked deleted=%d" % (kind, r["file_format"], r["record_count"]))
    extra = [f for f in files(t, "data") if not f.startswith(".") and "delete" in f]
    print("    on disk:", ", ".join("...-deletes.puffin" if f.endswith(".puffin") else "...-deletes.parquet"
                                    for f in extra))
    print("    rows left:", spark.table("lake.foodrun." + t).count())

# A second delete on the SAME data file:
for v in (2, 3):
    t = "orders_v%d" % v
    spark.sql("DELETE FROM lake.foodrun.%s WHERE order_id = 3" % t)
print("  after a 2nd delete on the same data file:")
for v in (2, 3):
    t = "lake.foodrun.orders_v%d" % v
    live = spark.sql("SELECT count(*) AS n, sum(record_count) AS rows FROM %s.delete_files" % t).first()
    ever = spark.sql("SELECT count(*) AS n FROM %s.all_delete_files" % t).first()["n"]
    print("    v%d: delete files in the current snapshot=%d (marking %d rows) | written in total=%d"
          % (v, live["n"], live["rows"], ever))
print("  Both keep ONE delete file per data file: the 2nd delete wrote a new file holding both rows")
print("  and replaced the old one. For v3 that is the RULE (at most one deletion vector per data file).")
print("  For v2 it is only this writer being careful (Spark + Iceberg 1.7+); older or other v2 writers")
print("  leave one more delete file per DELETE, and readers must merge them all.")

# ------------------------------------------------------------------ 2
print("\n== 2. Row lineage: _row_id and _last_updated_sequence_number (v3 only) ==")
spark.sql("CREATE TABLE lake.foodrun.orders (order_id BIGINT, city STRING, amount DOUBLE) USING iceberg "
          "TBLPROPERTIES ('format-version'='3', %s)" % MOR)
spark.sql("INSERT INTO lake.foodrun.orders VALUES %s" % ROWS)    # sequence number 1
spark.sql("DELETE FROM lake.foodrun.orders WHERE order_id = 4")      # sequence number 2
spark.sql("UPDATE lake.foodrun.orders SET amount = 200.0 WHERE order_id = 2")  # sequence number 3
q = ("SELECT order_id, city, amount, _row_id, _last_updated_sequence_number AS last_seq "
     "FROM lake.foodrun.orders ORDER BY order_id")
for r in spark.sql(q).collect():
    print("    order %d %-10s amount=%6.1f  _row_id=%d  last_updated_seq=%d"
          % (r["order_id"], r["city"], r["amount"], r["_row_id"], r["last_seq"]))
print("  order 2 was UPDATEd: its _row_id stayed 1, its sequence number moved to 3.")
print("  Incremental read: 'rows changed after sequence 1' ->",
      [r["order_id"] for r in spark.sql("SELECT order_id FROM lake.foodrun.orders "
                                         "WHERE _last_updated_sequence_number > 1").collect()])
try:
    spark.sql("SELECT _row_id FROM lake.foodrun.orders_v2").collect()
except Exception as e:
    print("  the same column on the v2 table:", why(e, 150))

# ------------------------------------------------------------------ 3
print("\n== 3. VARIANT: semi-structured data in one column (v3 only) ==")
spark.sql("ALTER TABLE lake.foodrun.orders ADD COLUMN payload VARIANT")
spark.sql("""INSERT INTO lake.foodrun.orders VALUES
  (5, 'Chennai', 410.0, parse_json('{"coupon": "FIRST50", "device": "ios", "items": [{"dish": "dosa", "qty": 2}]}')),
  (6, 'Pune',    120.0, parse_json('{"device": "android", "rider_note": "gate 2"}'))""")
q = """SELECT order_id,
              variant_get(payload, '$.coupon', 'string')        AS coupon,
              variant_get(payload, '$.device', 'string')        AS device,
              variant_get(payload, '$.items[0].dish', 'string') AS first_dish
       FROM lake.foodrun.orders WHERE order_id >= 5 ORDER BY order_id"""
for r in spark.sql(q).collect():
    print("    order %d  coupon=%-8s device=%-8s first_dish=%s"
          % (r["order_id"], r["coupon"], r["device"], r["first_dish"]))
print("  rows 1-3 have payload NULL: adding the column did not rewrite old files.")
try:
    spark.sql("ALTER TABLE lake.foodrun.orders_v2 ADD COLUMN payload VARIANT")
except Exception as e:
    print("  VARIANT on the v2 table:", why(e))

# ------------------------------------------------------------------ 4
print("\n== 4. Default values (in the v3 spec) ==")
try:
    spark.sql("ALTER TABLE lake.foodrun.orders ADD COLUMN tip DOUBLE DEFAULT 0.0")
    print("    added column tip with DEFAULT 0.0")
except Exception as e:
    print("    Spark + Iceberg 1.10:", why(e, 140))
print("  The spec supports them; engines are still catching up. Check YOUR engine before you rely on it.")

# ------------------------------------------------------------------ 5
print("\n== 5. Upgrade v2 -> v3 in place ==")
spark.sql("CREATE TABLE lake.foodrun.riders (rider_id BIGINT, city STRING) USING iceberg "
          "TBLPROPERTIES ('format-version'='2')")
spark.sql("INSERT INTO lake.foodrun.riders VALUES (101, 'Pune'), (102, 'Chennai')")
before = len(files("riders", "data"))
spark.sql("ALTER TABLE lake.foodrun.riders SET TBLPROPERTIES ('format-version'='3')")
after = len(files("riders", "data"))
print("    format-version now:", latest_metadata("riders")["format-version"],
      "| data files before/after the upgrade: %d/%d (nothing rewritten, metadata only)" % (before, after))
print("    old rows after the upgrade ->",
      [(r["rider_id"], r["_row_id"]) for r in
       spark.sql("SELECT rider_id, _row_id FROM lake.foodrun.riders ORDER BY rider_id").collect()],
      "(rider_id, _row_id)")
print("    (rows written before the upgrade have no lineage yet: _row_id is NULL until they are rewritten)")
try:
    spark.sql("ALTER TABLE lake.foodrun.riders SET TBLPROPERTIES ('format-version'='2')")
    print("    downgrade worked (unexpected)")
except Exception as e:
    print("    downgrade to v2:", why(e))

# ------------------------------------------------------------------ 6
print("\n== 6. What metadata.json says ==")
m = latest_metadata("orders")
print("    format-version:", m["format-version"])
print("    next-row-id:   ", m.get("next-row-id"), "(the next new row gets this _row_id)")
print("    last-sequence-number:", m["last-sequence-number"])
print("    schema columns:", [(f["name"], f["type"]) for f in m["schemas"][-1]["fields"]])
print("    files in data/:", ", ".join(
    sorted({("*.parquet" if f.endswith(".parquet") else "*-deletes.puffin" if f.endswith(".puffin") else f)
            for f in files("orders", "data") if not f.startswith(".")})))

spark.stop()
