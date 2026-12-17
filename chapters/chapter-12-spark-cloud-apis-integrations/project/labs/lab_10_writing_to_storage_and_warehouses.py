"""Lab 10: writing to cloud storage and warehouses.

Local folders stand in for object storage (s3a://, abfss://, gs:// behave the same from Spark's point of view,
apart from credentials and commit protocols), and DuckDB stands in for a cloud warehouse: the pattern
"Spark writes Parquet to a stage, the warehouse bulk-loads it" is how Snowflake COPY INTO, Redshift COPY and
BigQuery load jobs are fed.
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pyspark.sql import functions as F  # noqa: E402
from common import get_spark, human, WORK  # noqa: E402

base = WORK / "lab10"
shutil.rmtree(base, ignore_errors=True)
spark = get_spark("ch12-lab10")

orders = (spark.range(1_000_000)
          .select(F.col("id").alias("order_id"),
                  F.element_at(F.array(*[F.lit(c) for c in ["Bengaluru", "Chennai", "Mumbai", "Pune"]]), (F.col("id") % 4 + 1).cast("int")).alias("city"),
                  F.date_add(F.lit("2026-03-01"), (F.col("id") % 3).cast("int")).alias("order_date"),
                  (F.col("id") % 1000 + 100).cast("double").alias("total_amount")))


def files(path):
    fs = [p for p in Path(path).rglob("*.parquet")]
    return len(fs), sum(p.stat().st_size for p in fs)


print("== 1. Where the 'same' write goes on each cloud ==")
for cloud, uri in [("AWS S3", "s3a://foodrun-lake/silver/orders/"), ("Azure ADLS Gen2", "abfss://lake@foodrunacct.dfs.core.windows.net/silver/orders/"),
                   ("GCP GCS", "gs://foodrun-lake/silver/orders/"), ("Databricks UC volume", "/Volumes/main/foodrun/raw/orders/")]:
    print(f"    {cloud:22s} {uri}")

print("\n== 2. partitionBy layout and file counts ==")
out = base / "orders_by_date"
orders.write.mode("overwrite").partitionBy("order_date").parquet(str(out))
n, size = files(out)
print(f"    default: {n} files, {human(size)} | folders: {sorted(p.name for p in out.iterdir() if p.is_dir())}")
print(f"    _SUCCESS marker written: {(out / '_SUCCESS').exists()}  (downstream jobs on plain Parquet wait for it)")
out2 = base / "orders_by_date_repart"
orders.repartition("order_date").write.mode("overwrite").partitionBy("order_date").parquet(str(out2))
print(f"    repartition('order_date') first: {files(out2)[0]} files (one per date)")
out3 = base / "orders_capped"
orders.repartition("order_date").write.mode("overwrite").option("maxRecordsPerFile", 100_000).partitionBy("order_date").parquet(str(out3))
print(f"    + maxRecordsPerFile=100000: {files(out3)[0]} files (caps huge files without changing parallelism)")

print("\n== 3. Delta instead of plain Parquet: the commit is the log entry, not _SUCCESS ==")
d = base / "orders_delta"
orders.write.format("delta").partitionBy("order_date").save(str(d))
orders.limit(10).write.format("delta").mode("append").save(str(d))
logs = sorted(p.name for p in (d / "_delta_log").glob("*.json"))
print(f"    log files: {logs}")
print("    Readers see version 0 or version 1, never a half-written append. On S3, Delta needs a commit coordinator for")
print("    multi-cluster writers (DynamoDB LogStore in OSS; Databricks handles it) ⚠️ VERIFY for your platform.")

print("\n== 4. Loading a warehouse: Spark writes a stage, the warehouse bulk-loads it ==")
stage = base / "stage" / "city_daily"
(orders.groupBy("order_date", "city").agg(F.count("*").alias("orders"), F.round(F.sum("total_amount"), 2).alias("revenue"))
       .coalesce(1).write.mode("overwrite").parquet(str(stage)))
try:
    import duckdb
    con = duckdb.connect(str(base / "warehouse.duckdb"))
    con.execute("CREATE OR REPLACE TABLE city_daily (order_date DATE, city VARCHAR, orders BIGINT, revenue DOUBLE)")
    con.execute(f"COPY city_daily FROM '{stage}/*.parquet' (FORMAT PARQUET)")       # ~ Snowflake COPY INTO / Redshift COPY
    rows, rev = con.execute("SELECT count(*), round(sum(revenue), 2) FROM city_daily").fetchone()
    print(f"    COPY loaded {rows} rows into the warehouse table, revenue {rev}")
    print(f"    sample: {con.execute('SELECT * FROM city_daily ORDER BY order_date, city LIMIT 2').fetchall()}")
except ImportError:
    print("    (pip install duckdb to run this step)")
print("    Same idea on each cloud: Snowflake COPY INTO from a stage, Redshift COPY from S3, BigQuery load job from GCS,")
print("    Synapse COPY INTO from ADLS. Connectors (lesson 09) do exactly this under the hood for big writes.")
spark.stop()
