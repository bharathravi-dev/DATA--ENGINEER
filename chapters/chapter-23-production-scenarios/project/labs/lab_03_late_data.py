"""Lab 03 (scenario 3): data arrived 2 days late. The daily revenue table for 03-03 was published on 03-04;
on 03-05 a partner's file for 03-03 lands. Find what's affected, recompute only those partitions, and tell
consumers. Also: what a streaming job with a 1-day watermark would have done."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyspark.sql import functions as F  # noqa: E402

from common import fresh, get_spark, orders, title  # noqa: E402

spark = get_spark("lab03")
base = fresh("lab03")
raw, gold = str(base / "raw_orders"), str(base / "daily_revenue")

o = orders(spark, 300_000, start="2026-03-01", days=5).withColumn("ingest_date", F.col("order_date"))
on_time = o.where(~((F.col("order_date") == "2026-03-03") & (F.col("restaurant_id") % 10 == 0)))
late = (o.where((F.col("order_date") == "2026-03-03") & (F.col("restaurant_id") % 10 == 0))
        .withColumn("ingest_date", F.lit("2026-03-05").cast("date")))
on_time.write.format("delta").partitionBy("order_date").save(raw)


def build_gold(dates=None):
    df = spark.read.format("delta").load(raw)
    if dates:
        df = df.where(F.col("order_date").isin(dates))
    agg = df.groupBy("order_date").agg(F.count("*").alias("orders"), F.round(F.sum("amount"), 2).alias("revenue"))
    w = agg.write.format("delta").mode("overwrite")
    if dates:
        w = w.option("replaceWhere", "order_date IN ({})".format(",".join(f"'{d}'" for d in dates)))
    w.partitionBy("order_date").save(gold)


title("1. as published on 03-04")
build_gold()
before = {str(r.order_date): (r.orders, r.revenue) for r in spark.read.format("delta").load(gold).collect()}
print("  ", sorted(before.items()))

title("2. 03-05: the partner's file for 03-03 lands (10% of that day's orders)")
late.write.format("delta").mode("append").save(raw)
affected = [str(r.order_date) for r in spark.read.format("delta").load(raw)
            .where(F.col("ingest_date") == "2026-03-05").where(F.col("order_date") < "2026-03-05")
            .select("order_date").distinct().collect()]
print(f"  late rows: {late.count():,}; event dates affected: {affected}")

title("3. recompute only the affected partitions (idempotent, replaceWhere)")
build_gold(affected)
after = {str(r.order_date): (r.orders, r.revenue) for r in spark.read.format("delta").load(gold).collect()}
for d in sorted(after):
    flag = "  <- restated" if after[d] != before.get(d) else ""
    print(f"   {d}: {before.get(d)} -> {after[d]}{flag}")
assert [d for d in after if after[d] != before.get(d)] == affected
hist = spark.sql(f"DESCRIBE HISTORY delta.`{gold}`").select("version", "operation", "operationParameters").first()
print(f"  latest gold commit: v{hist.version} {hist.operation} predicate={hist.operationParameters.get('predicate')}")

title("4. what a stream with a 1-day watermark would have done")
print("  The late rows are 2 days behind the max event time seen, so a 1-day watermark drops them (Ch 14).")
print("  Either widen the watermark (more state), or route late rows to a side table and restate with batch, as above.")

title("5. the communication part")
print("  Tell consumers: which dates changed, by how much, why; publish a 'restated' flag/date per partition;")
print("  agree a lateness policy (e.g. numbers final after 3 days) so finance knows when a day is closed.")
spark.stop()
