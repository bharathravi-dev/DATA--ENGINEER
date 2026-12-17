"""Lab 04 (scenario 4): backfill one year of history. A new column (net_amount) must be computed for 2025.
A backfill driver processes month by month, records progress in a control table, fails halfway (month 7),
resumes without redoing finished months, and verifies every month against the source."""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyspark.sql import functions as F  # noqa: E402

from common import fresh, get_spark, orders, title  # noqa: E402

spark = get_spark("lab04")
base = fresh("lab04")
src, tgt, ctl = str(base / "orders"), str(base / "orders_enriched"), str(base / "_backfill_control")
orders(spark, 730_000, start="2025-01-01", days=365).withColumn("month", F.date_format("order_date", "yyyy-MM")) \
    .write.format("delta").partitionBy("month").save(src)
MONTHS = [f"2025-{m:02d}" for m in range(1, 13)]


def done_months():
    try:
        return {r.month for r in spark.read.format("delta").load(ctl).where("status = 'done'").collect()}
    except Exception:  # noqa: BLE001  (control table not created yet)
        return set()


def process(month, fail_on=None):
    if month == fail_on:
        raise RuntimeError(f"cluster preempted during {month}")
    df = (spark.read.format("delta").load(src).where(F.col("month") == month)
          .withColumn("net_amount", F.round(F.col("amount") * 0.82, 2)))           # e.g. after commission
    (df.write.format("delta").mode("overwrite").option("replaceWhere", f"month = '{month}'")
     .partitionBy("month").save(tgt))
    n = df.count()
    spark.createDataFrame([(month, "done", n, str(date.today()))], "month STRING, status STRING, rows LONG, run_date STRING") \
        .write.format("delta").mode("append").save(ctl)
    return n


def backfill(fail_on=None):
    todo = [m for m in MONTHS if m not in done_months()]
    print(f"  to do: {len(todo)} months ({todo[0] if todo else '-'} .. {todo[-1] if todo else '-'})")
    for m in todo:
        n = process(m, fail_on)
        print(f"    {m}: {n:,} rows")


title("1. run the backfill; it fails in July")
try:
    backfill(fail_on="2025-07")
except RuntimeError as e:
    print(f"  FAILED: {e}")
print(f"  months done: {sorted(done_months())}")

title("2. resume: only the remaining months run")
backfill()

title("3. verify every month: rows and totals vs source")
s = spark.read.format("delta").load(src).groupBy("month").agg(F.count("*").alias("n"), F.sum("amount").alias("amt"))
t = spark.read.format("delta").load(tgt).groupBy("month").agg(F.count("*").alias("n2"), F.sum("amount").alias("amt2"))
bad = s.join(t, "month", "left").where("n2 IS NULL OR n <> n2 OR abs(amt - amt2) > 0.01").count()
print(f"  months with mismatches: {bad} of 12")
assert bad == 0

title("4. rules of a safe backfill")
for line in ["Chunk by partition (day/month) so each unit is small, idempotent (replaceWhere) and retryable.",
             "Record progress in a control table; resume skips finished chunks.",
             "Run newest-first if consumers care most about recent data; oldest-first if later months depend on earlier ones.",
             "Bound parallelism and use a separate cluster/queue so daily jobs keep their SLA.",
             "Write to a new table or column and switch consumers after verification, if the change is risky.",
             "Estimate first: rows x cost per row from one month, then the whole year (time and money)."]:
    print("  -", line)
spark.stop()
