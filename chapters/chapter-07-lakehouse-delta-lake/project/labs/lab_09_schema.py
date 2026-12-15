"""Lab for lesson 09: Delta guards the table's schema, and lets you change it on purpose.

Prints:
  1. enforcement: an extra column and a wrong type are both refused
  2. evolution: mergeSchema adds the new column; a missing column becomes NULL
  3. overwriteSchema: change a column's type by rewriting the table
  4. schema evolution inside MERGE
  5. ALTER TABLE: add a column; rename one (needs column mapping)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F

from common import ORDER_DDL, fresh_dir, get_spark, make_orders, short_error

spark = get_spark("lab09")
path = os.path.join(fresh_dir("lab09"), "orders")
T = "delta.`%s`" % path
orders = spark.createDataFrame(make_orders(100), ORDER_DDL)
orders.write.format("delta").save(path)


def columns():
    return ", ".join("%s:%s" % (f.name, f.dataType.simpleString())
                     for f in spark.read.format("delta").load(path).schema.fields[-3:])


def attempt(label, fn):
    try:
        fn()
        print("    %-38s OK" % label)
    except Exception as e:  # noqa: BLE001
        print("    %-38s REFUSED %s" % (label, short_error(e, 120)))


new = spark.createDataFrame(make_orders(5, first_id=101, seed=8), ORDER_DDL)

print("== 1. Schema enforcement ==")
with_tip = new.withColumn("tip_amount", F.lit(20))
attempt("append with an extra column", lambda: with_tip.write.format("delta").mode("append").save(path))
as_text = new.withColumn("total_amount", F.col("total_amount").cast("string"))
attempt("append total_amount as STRING", lambda: as_text.write.format("delta").mode("append").save(path))
print("    rows still:", spark.read.format("delta").load(path).count())

print()
print("== 2. Schema evolution with mergeSchema ==")
attempt("append extra column + mergeSchema",
        lambda: with_tip.write.format("delta").mode("append").option("mergeSchema", "true").save(path))
print("    last 3 columns now:", columns())
spark.sql("SELECT tip_amount IS NULL AS tip_is_null, count(*) AS n FROM %s GROUP BY 1 ORDER BY 1" % T).show()
no_payment = new.drop("payment_method").withColumn("tip_amount", F.lit(10))
attempt("append WITHOUT payment_method", lambda: no_payment.write.format("delta").mode("append").save(path))
print("    rows with NULL payment_method:",
      spark.read.format("delta").load(path).where("payment_method IS NULL").count())

print()
print("== 3. Change a type: overwriteSchema ==")
attempt("mergeSchema, total_amount INT->STRING",
        lambda: as_text.write.format("delta").mode("append").option("mergeSchema", "true").save(path))
current = spark.read.format("delta").load(path)
as_decimal = current.withColumn("total_amount", F.col("total_amount").cast("decimal(10,2)"))
attempt("overwrite + overwriteSchema",
        lambda: as_decimal.write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(path))
print("    total_amount is now:",
      [f.dataType.simpleString() for f in spark.read.format("delta").load(path).schema if f.name == "total_amount"])

print()
print("== 4. Schema evolution in MERGE ==")
src = spark.read.format("delta").load(path).where("order_id <= 3") \
    .withColumn("rating", F.lit(5)).withColumn("status", F.lit("DELIVERED"))
src.createOrReplaceTempView("src")
merge = "MERGE INTO %s t USING src s ON t.order_id = s.order_id WHEN MATCHED THEN UPDATE SET * " \
        "WHEN NOT MATCHED THEN INSERT *" % T
attempt("MERGE, new rating column, autoMerge off", lambda: spark.sql(merge))
print("    last 3 columns:", columns())
spark.conf.set("spark.databricks.delta.schema.autoMerge.enabled", "true")
attempt("same MERGE with autoMerge on", lambda: spark.sql(merge))
spark.conf.set("spark.databricks.delta.schema.autoMerge.enabled", "false")
print("    last 3 columns:", columns())
spark.sql("SELECT rating, count(*) AS n FROM %s GROUP BY rating ORDER BY rating" % T).show()

print("== 5. ALTER TABLE ==")
attempt("ADD COLUMNS (coupon STRING)", lambda: spark.sql("ALTER TABLE %s ADD COLUMNS (coupon STRING)" % T))
attempt("RENAME COLUMN items TO item_count",
        lambda: spark.sql("ALTER TABLE %s RENAME COLUMN items TO item_count" % T))
spark.sql("""ALTER TABLE %s SET TBLPROPERTIES (
    'delta.columnMapping.mode' = 'name',
    'delta.minReaderVersion' = '2', 'delta.minWriterVersion' = '5')""" % T)
attempt("RENAME after column mapping on",
        lambda: spark.sql("ALTER TABLE %s RENAME COLUMN items TO item_count" % T))
print("    columns now:", [f.name for f in spark.read.format("delta").load(path).schema][5:])
spark.sql("DESCRIBE HISTORY %s" % T).orderBy("version").select("version", "operation").show(truncate=False)
