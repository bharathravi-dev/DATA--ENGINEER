"""Lab 01 (scenario 1): a pipeline failed halfway. How do you rerun it without duplicates?
A daily job loads 3 cities into a Delta table, one write per city, and crashes after the second. Rerunning with
append duplicates two cities; partition overwrite (replaceWhere) and MERGE make the rerun safe."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyspark.sql import functions as F  # noqa: E402

from common import fresh, get_spark, title  # noqa: E402

spark = get_spark("lab01")
base = fresh("lab01")
CITIES = ["Pune", "Delhi", "Mumbai"]
src = (spark.range(30_000).withColumnRenamed("id", "order_id")
       .withColumn("city", F.element_at(F.array(*[F.lit(c) for c in CITIES]), (F.col("order_id") % 3 + 1).cast("int")))
       .withColumn("order_date", F.lit("2026-03-05").cast("date"))
       .withColumn("amount", (F.col("order_id") % 500 + 100).cast("double")))


class Crash(Exception):
    pass


def run(mode, table, crash_after=None):
    for i, city in enumerate(CITIES):
        if crash_after is not None and i == crash_after:
            raise Crash(f"executor lost while loading {city}")
        df = src.where(F.col("city") == city)
        if mode == "append":
            df.write.format("delta").mode("append").save(table)
        elif mode == "replaceWhere":
            (df.write.format("delta").mode("overwrite")
             .option("replaceWhere", f"order_date = '2026-03-05' AND city = '{city}'").save(table))
        elif mode == "merge":
            from delta.tables import DeltaTable
            if not DeltaTable.isDeltaTable(spark, table):
                df.limit(0).write.format("delta").save(table)
            (DeltaTable.forPath(spark, table).alias("t").merge(df.alias("s"), "t.order_id = s.order_id")
             .whenMatchedUpdateAll().whenNotMatchedInsertAll().execute())


def check(table):
    d = spark.read.format("delta").load(table)
    return d.count(), d.count() - d.select("order_id").distinct().count()


for mode in ("append", "replaceWhere", "merge"):
    title(f"{mode}: run crashes after 2 of 3 cities, then the scheduler retries the whole job")
    table = str(base / mode)
    try:
        run(mode, table, crash_after=2)
    except Crash as e:
        print(f"  run 1 failed: {e}; rows so far: {check(table)[0]:,}")
    run(mode, table)
    rows, dups = check(table)
    print(f"  after retry: {rows:,} rows (expected 30,000), duplicate order_ids: {dups:,}")
    if mode != "append":
        assert rows == 30_000 and dups == 0

title("why each write is safe on its own")
hist = spark.sql(f"DESCRIBE HISTORY delta.`{base / 'replaceWhere'}`").select("version", "operation").collect()
print("  Delta history of the replaceWhere table:", [(r.version, r.operation) for r in hist][::-1])
print("  Each write is one atomic commit: a crash mid-write leaves no partial files visible. The danger is a JOB made")
print("  of several writes. Make every write idempotent (overwrite its slice or MERGE on a key) and a retry of the")
print("  whole job is harmless. Append is only safe with a dedup key or a 'already loaded' check (e.g. txnAppId/txnVersion).")
spark.stop()
