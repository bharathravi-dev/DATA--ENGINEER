"""Lab 02 (scenario 2): the source added, removed or renamed a column.
Day 1 has the agreed schema. Day 2 adds `tip`, drops `coupon` and renames `amount` to `total_amount`.
See what Delta does by default, with mergeSchema, and how a schema contract check catches the rename first."""
import sys
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyspark.sql import functions as F  # noqa: E402
from pyspark.sql.utils import AnalysisException  # noqa: E402

from common import fresh, get_spark, title  # noqa: E402

spark = get_spark("lab02")
base = fresh("lab02")
table = str(base / "orders")
day1 = spark.createDataFrame([(1, "Pune", 450.0, "WELCOME"), (2, "Delhi", 300.0, None)],
                             "order_id INT, city STRING, amount DOUBLE, coupon STRING")
day2 = spark.createDataFrame([(3, "Pune", 520.0, 20.0), (4, "Mumbai", 610.0, 0.0)],
                             "order_id INT, city STRING, total_amount DOUBLE, tip DOUBLE")
day1.write.format("delta").save(table)

title("1. default: Delta enforces the schema and rejects the write")
try:
    day2.write.format("delta").mode("append").save(table)
except AnalysisException as e:
    print("  rejected:", str(e).splitlines()[0][:140])
print("  Good: a silent schema change is stopped at the door instead of corrupting the table.")

title("2. mergeSchema: additive changes accepted... and the rename becomes silent data loss")
day2.write.format("delta").mode("append").option("mergeSchema", "true").save(table)
spark.read.format("delta").load(table).orderBy("order_id").show()
s = spark.read.format("delta").load(table).agg(F.sum("amount")).first()[0]
print(f"  sum(amount) = {s}: the new orders' amounts went into a NEW column; every revenue report is now short.")
print("  mergeSchema is right for additions (tip), wrong as a blanket setting: a rename looks like add + drop.")

title("3. a contract check before loading: classify every difference")
contract = {"order_id": "int", "city": "string", "amount": "double", "coupon": "string"}


def diff_schema(df, contract):
    got = {f.name: f.dataType.simpleString() for f in df.schema.fields}
    added = {c: t for c, t in got.items() if c not in contract}
    removed = {c: t for c, t in contract.items() if c not in got}
    retyped = {c: (contract[c], got[c]) for c in got if c in contract and got[c] != contract[c]}
    renames = [(r, a) for r, rt in removed.items() for a, at in added.items()          # same type + similar name
               if rt == at and SequenceMatcher(None, r, a).ratio() >= 0.5]
    return added, removed, retyped, renames


added, removed, retyped, renames = diff_schema(day2, contract)
print(f"  added {added}; removed {removed}; retyped {retyped}; possible renames {renames}")
print("  Policy: additive and nullable -> accept (mergeSchema); removed or retyped -> hold and ask the producer;")
print("  possible rename -> hold, confirm, then map it explicitly.")

title("4. the fix: map the rename, keep the history, add the new column")
fresh("lab02")
day1.write.format("delta").save(table)
fixed = day2.withColumnRenamed("total_amount", "amount").withColumn("coupon", F.lit(None).cast("string"))
fixed.write.format("delta").mode("append").option("mergeSchema", "true").save(table)
out = spark.read.format("delta").load(table)
out.orderBy("order_id").show()
print(f"  sum(amount) = {out.agg(F.sum('amount')).first()[0]} (all four orders); schema: {[f.name for f in out.schema.fields]}")
assert out.agg(F.sum("amount")).first()[0] == 1880.0

title("5. renaming a column in your own Delta table without rewriting data")
spark.sql(f"""ALTER TABLE delta.`{table}` SET TBLPROPERTIES ('delta.columnMapping.mode' = 'name',
              'delta.minReaderVersion' = '2', 'delta.minWriterVersion' = '5')""")
spark.sql(f"ALTER TABLE delta.`{table}` RENAME COLUMN amount TO total_amount")
print("  columns now:", spark.read.format("delta").load(table).columns)
print("  Column mapping makes RENAME/DROP COLUMN metadata-only. Readers on old names break, so treat it as a")
print("  breaking change: announce it, keep a view with the old name for a deprecation period.")
spark.stop()
