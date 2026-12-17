"""Lab 08: JDBC reads and writes, single-threaded vs parallel, and the traps.

SQLite stands in for Postgres/MySQL/SQL Server: the Spark options are identical, only the URL and driver change.
  jdbc:postgresql://host:5432/db   driver org.postgresql.Driver           package org.postgresql:postgresql
  jdbc:mysql://host:3306/db        driver com.mysql.cj.jdbc.Driver        package com.mysql:mysql-connector-j
  jdbc:sqlserver://host:1433;databaseName=db  driver com.microsoft.sqlserver.jdbc.SQLServerDriver
"""
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pyspark.sql import functions as F  # noqa: E402
from common import get_spark, make_orders_db, jdbc_url, WORK  # noqa: E402

db = WORK / "lab08" / "oltp.db"
make_orders_db(db, n=400_000)
spark = get_spark("ch12-lab08")
URL = jdbc_url(db)


def reader(**opts):
    r = spark.read.format("jdbc").option("url", URL).option("driver", "org.sqlite.JDBC")
    for k, v in opts.items():
        r = r.option(k, v)
    return r.load()


def per_partition(df):
    return df.rdd.mapPartitions(lambda it: [sum(1 for _ in it)]).collect()


reader(dbtable="orders").limit(10).collect()   # warm-up (JVM, driver class loading) so timings are fair
print("== 1. Default read: ONE partition, one connection, one task ==")
t0 = time.time()
df = reader(dbtable="orders")
print(f"    partitions={df.rdd.getNumPartitions()} rows per partition={per_partition(df)} ({time.time()-t0:.2f}s)")

print("\n== 2. Parallel read: partitionColumn + lowerBound + upperBound + numPartitions ==")
lo, hi = sqlite3.connect(db).execute("SELECT min(order_id), max(order_id) FROM orders").fetchone()
t0 = time.time()
df = reader(dbtable="orders", partitionColumn="order_id", lowerBound=lo, upperBound=hi + 1, numPartitions=8)
print(f"    bounds from the DB: {lo}..{hi} | partitions={df.rdd.getNumPartitions()} rows={per_partition(df)} ({time.time()-t0:.2f}s)")
print("    Spark builds one query per partition: WHERE order_id < b1 / >= b1 AND < b2 / ... / >= b7 (first and last are open-ended)")

print("\n== 3. Bad bounds don't filter, they skew: rows outside the bounds all land in the first/last partition ==")
df = reader(dbtable="orders", partitionColumn="order_id", lowerBound=1, upperBound=50_000, numPartitions=8)
print(f"    bounds 1..50,000 on 400,000 ids -> rows per partition={per_partition(df)}")
df = reader(dbtable="orders", partitionColumn="restaurant_id", lowerBound=1, upperBound=501, numPartitions=8)
print(f"    on restaurant_id 1..500 (uniform) -> {per_partition(df)}  (fine; a skewed column would not be)")

print("\n== 4. predicates: you choose each partition's WHERE clause (good for dates / non-numeric keys) ==")
preds = [f"created_at >= '2026-03-01 {h:02d}:00:00' AND created_at < '2026-03-01 {h+6:02d}:00:00'" if h < 18 else
         "created_at >= '2026-03-01 18:00:00'" for h in (0, 6, 12, 18)]
df = spark.read.jdbc(URL, "orders", predicates=preds, properties={"driver": "org.sqlite.JDBC"})
print(f"    4 time slices -> partitions={df.rdd.getNumPartitions()} rows={per_partition(df)}")

print("\n== 5. Push work into the database: query / subquery, and filter pushdown ==")
agg = reader(query="SELECT city, count(*) AS n, round(sum(total_amount), 2) AS revenue FROM orders WHERE status='DELIVERED' GROUP BY city")
print(f"    query option (aggregated in SQLite, {agg.count()} rows come back): {agg.dtypes}")
print(f"    {[(r.city, int(r.n), float(r.revenue)) for r in agg.orderBy('city').limit(2).collect()]} ...")
print("    Note the types: SQLite's driver reports computed columns as DECIMAL(38,18). Cast before writing to the lake.")
f = reader(dbtable="orders").filter("status = 'CANCELLED'").select("order_id", "total_amount")
plan = f._jdf.queryExecution().executedPlan().toString()
pushed = plan[plan.find("PushedFilters"):].split("]")[0] + "]"
print(f"    DataFrame filter -> {pushed}  (runs as WHERE in the DB; only 2 columns selected)")

print("\n== 6. fetchsize: rows per network round trip (Oracle defaults to 10!, Postgres to all rows) ==")
for fs in [10, 10_000]:
    t0 = time.time()
    reader(dbtable="orders", fetchsize=fs).agg(F.sum("total_amount")).collect()
    print(f"    fetchsize={fs:6d}: {time.time()-t0:.2f}s  (SQLite is local, so the gap is small; over a network it's large)")

print("\n== 7. Writing back over JDBC: batchsize, numPartitions = number of connections, modes ==")
summary = reader(dbtable="orders").groupBy("restaurant_id").agg(F.count("*").alias("orders"))
t0 = time.time()
(summary.repartition(1)   # SQLite allows one writer at a time; Postgres/MySQL can take several connections
        .write.format("jdbc").option("url", URL).option("driver", "org.sqlite.JDBC")
        .option("dbtable", "restaurant_order_counts").option("batchsize", 5000)
        .mode("overwrite").save())
n = sqlite3.connect(db).execute("SELECT count(*), sum(orders) FROM restaurant_order_counts").fetchone()
print(f"    wrote {n[0]} rows (sum of orders {n[1]}) in {time.time()-t0:.2f}s with mode=overwrite")
print("    overwrite DROPs and re-creates the table (indexes and grants are lost) unless option truncate=true.")
print("    For upserts, write to a staging table then run MERGE / INSERT ... ON CONFLICT in the database.")
spark.stop()
