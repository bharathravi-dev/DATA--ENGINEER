"""Lab for lesson 13: built-in functions vs Python UDF vs pandas UDF, timed on 2,000,000 rows."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window
from pyspark.sql.types import *  # noqa: F401,F403

from common import *  # noqa: F401,F403

import time

import pandas as pd

spark = get_spark("lab14")
df = spark.range(2_000_000).withColumn("amount", (F.col("id") % 1000).cast("double")).cache()
df.count()


@F.udf("double")
def gst_py(x):
    return round(x * 1.05, 2) if x is not None else None


@F.pandas_udf("double")
def gst_pd(s: pd.Series) -> pd.Series:
    return (s * 1.05).round(2)


def best(f, n=3):
    t = []
    for _ in range(n):
        t0 = time.time(); f(); t.append(time.time() - t0)
    return min(t)


cases = [
    ("built-in: round(amount * 1.05, 2)", lambda: df.select(F.round(F.col("amount") * 1.05, 2).alias("g")).agg(F.sum("g")).collect()),
    ("pandas UDF (Arrow, vectorized)", lambda: df.select(gst_pd("amount").alias("g")).agg(F.sum("g")).collect()),
    ("Python UDF (row at a time)", lambda: df.select(gst_py("amount").alias("g")).agg(F.sum("g")).collect()),
]
print("== Add 5% GST to 2,000,000 amounts, then sum (best of 3) ==")
base = None
for name, f in cases:
    s = best(f)
    base = base or s
    print("    %-36s %.2f s  (%.1fx the built-in)" % (name, s, s / base))

print()
print("== Plans ==")
for name, d in [("built-in", df.select(F.round(F.col("amount") * 1.05, 2))),
                ("pandas UDF", df.select(gst_pd("amount"))), ("Python UDF", df.select(gst_py("amount")))]:
    ops = [l.strip().split(" ")[1] if l.strip().startswith(("+-", "*(")) else l.strip().split(" ")[0]
           for l in d._jdf.queryExecution().executedPlan().toString().splitlines()]
    print("    %-10s %s" % (name, " <- ".join(o for o in ops if o)[:100]))

print()
print("== Same answer? ==")
print("   ", df.select(F.sum(F.round(F.col("amount") * 1.05, 2))).first()[0],
      df.select(F.sum(gst_pd("amount"))).first()[0], df.select(F.sum(gst_py("amount"))).first()[0])
spark.stop()
