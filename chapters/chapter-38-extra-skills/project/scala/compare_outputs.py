"""Run the same query in PySpark and check the Scala and Java outputs are identical to it."""
import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent


def pyspark_daily(path: str):
    from pyspark.sql import SparkSession
    from pyspark.sql import functions as F
    spark = (SparkSession.builder.master("local[*]").config("spark.ui.enabled", "false")
             .config("spark.sql.session.timeZone", "UTC").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    d = spark.read.parquet(path).filter("status = 'delivered'")
    rows = (d.groupBy(F.date_format("placed_ts", "yyyy-MM-dd").alias("day"), "city")
             .agg(F.count(F.lit(1)).alias("orders"), F.round(F.sum("amount"), 2).alias("revenue"),
                  F.round(F.avg("delivery_min"), 3).alias("avg_min"))
             .orderBy("day", "city").collect())
    spark.stop()
    return [tuple(r) for r in rows]


def read(out: str):
    return duckdb.sql(f"SELECT * FROM '{HERE / out / 'daily_city'}/*.parquet' ORDER BY day, city").fetchall()


if __name__ == "__main__":
    data = sys.argv[1] if len(sys.argv) > 1 else str(HERE.parent / "data" / "orders_1000000.parquet")
    want = pyspark_daily(data)
    for lang in ["scala", "java"]:
        got = read(f"out/{lang}")
        assert got == want, f"{lang} differs from PySpark"
        print(f"{lang}: {len(got)} rows, identical to PySpark")
