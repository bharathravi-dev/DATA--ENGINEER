"""Lab for lesson 06: a generic flatten() for deeply nested JSON."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window  # noqa: F401

from common import *  # noqa: F401,F403

from pyspark.sql.types import ArrayType, MapType, StructType  # noqa: E402

def flatten(df, sep="__", explode_arrays=False):
    """Flatten every struct into top-level columns named parent__child.
    Arrays of structs are exploded (explode_outer) when explode_arrays=True, otherwise kept as arrays.
    Repeats until no struct (or array of struct) is left."""
    while True:
        fields = df.schema.fields
        struct_cols = [f.name for f in fields if isinstance(f.dataType, StructType)]
        array_cols = [f.name for f in fields if explode_arrays and isinstance(f.dataType, ArrayType)
                      and isinstance(f.dataType.elementType, StructType)]
        if not struct_cols and not array_cols:
            return df
        if array_cols:                      # one array at a time, or we'd create a cross product
            c = array_cols[0]
            df = df.withColumn(c, F.explode_outer(c))
            continue
        cols = []
        for f in fields:
            if f.name in struct_cols:
                cols += [F.col(f"`{f.name}`.`{s.name}`").alias(f"{f.name}{sep}{s.name}") for s in f.dataType.fields]
            else:
                cols.append(F.col(f"`{f.name}`"))
        df = df.select(cols)

spark = get_spark("lab06")
ev = spark.read.json(events_path())

print("== 1. flatten(): structs only ==")
flat = flatten(ev)
print("    columns:", len(flat.columns))
for c, t in flat.dtypes:
    print("      %-36s %s" % (c, t[:60]))
print("    rows:", flat.count())

print()
print("== 2. flatten(explode_arrays=True): structs AND arrays of structs ==")
flat2 = flatten(ev, explode_arrays=True)
print("    columns:", len(flat2.columns), "| rows:", flat2.count(), "(one per item)")
flat2.select("order__order_id", "order__items__sku", "order__items__qty", "order__customer__address__geo__lat").show(3)

print("== 3. Why a blind flatten is risky ==")
print("    struct 'tags' became", [c for c in flat.columns if c.startswith("tags")],
      "-> a new tag key tomorrow = a new column")
print("    grain changed: order-level columns are repeated on every item row ->",
      "sum of order_id-level counts would be wrong:", flat2.count(), "rows vs", ev.count(), "orders")
spark.stop()
