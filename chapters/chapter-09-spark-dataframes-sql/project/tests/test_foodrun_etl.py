"""Unit tests for the FoodRun ETL. Run: python -m pytest -q tests"""
import datetime as dt

from pyspark.testing import assertDataFrameEqual, assertSchemaEqual
from pyspark.sql.types import StructType

import foodrun_etl as etl

T = dt.datetime


def orders_df(spark, rows):
    return spark.createDataFrame(rows, "order_id BIGINT, order_ts TIMESTAMP, restaurant_id INT, customer_id INT, "
                                       "status STRING, payment_method STRING, items INT, total_amount DOUBLE, "
                                       "coupon STRING, updated_at TIMESTAMP")


def test_latest_per_order_keeps_newest_update(spark):
    df = orders_df(spark, [
        (1, T(2026, 3, 1, 12), 1, 9, "DELIVERED", "UPI", 2, 300.0, None, T(2026, 3, 1, 12, 40)),
        (1, T(2026, 3, 1, 12), 1, 9, "CANCELLED", "UPI", 2, 300.0, None, T(2026, 3, 1, 14, 40)),
        (2, T(2026, 3, 1, 13), 2, 8, "DELIVERED", "CARD", 1, 150.0, None, T(2026, 3, 1, 13, 40)),
        (2, T(2026, 3, 1, 13), 2, 8, "DELIVERED", "CARD", 1, 150.0, None, T(2026, 3, 1, 13, 40)),  # exact dupe
    ])
    out = etl.latest_per_order(df).select("order_id", "status")
    assertDataFrameEqual(out, spark.createDataFrame([(1, "CANCELLED"), (2, "DELIVERED")], "order_id BIGINT, status STRING"))


def test_split_bad_tags_reasons(spark):
    raw = orders_df(spark, [
        (1, T(2026, 3, 1, 12), 1, 9, "DELIVERED", "UPI", 2, 300.0, None, T(2026, 3, 1, 12, 40)),
        (None, T(2026, 3, 1, 12), 1, 9, "DELIVERED", "UPI", 2, 300.0, None, None),
        (3, T(2026, 3, 1, 12), 1, 9, "LOST", "UPI", 2, 300.0, None, None),
        (4, T(2026, 3, 1, 12), 1, 9, "DELIVERED", "UPI", 2, -5.0, None, None),
    ]).selectExpr("*", "CAST(NULL AS STRING) AS _corrupt_record", "'f.csv' AS source_file")
    good, bad = etl.split_bad(raw)
    assert [r.order_id for r in good.collect()] == [1]
    reasons = {r.problem for r in bad.collect()}
    assert reasons == {"missing order_id", "bad status", "negative amount"}


def test_clean_fills_payment_and_adds_date(spark):
    df = orders_df(spark, [(1, T(2026, 3, 2, 23, 30), 1, 9, "DELIVERED", None, 2, 300.0, None, None)]) \
        .withColumn("source_file", __import__("pyspark.sql.functions", fromlist=["lit"]).lit("x"))
    row = etl.clean(df).collect()[0]
    assert row.payment_method == "UNKNOWN"
    assert row.order_date == dt.date(2026, 3, 2)
    assert row.order_hour == 23
    assert "source_file" not in etl.clean(df).columns


def test_city_daily_counts_and_revenue(spark):
    enriched = spark.createDataFrame([
        (dt.date(2026, 3, 1), "Mumbai", 1, "DELIVERED", 500.0),
        (dt.date(2026, 3, 1), "Mumbai", 2, "CANCELLED", 300.0),
        (dt.date(2026, 3, 1), "Mumbai", 1, "DELIVERED", 100.0),
    ], "order_date DATE, city STRING, customer_id INT, status STRING, total_amount DOUBLE")
    r = etl.city_daily(enriched).collect()[0]
    assert (r.orders, r.delivered, r.revenue, r.cancel_pct, r.customers) == (3, 2, 600.0, 33.3, 2)


def test_top_restaurants_ties_share_rank(spark):
    enriched = spark.createDataFrame([
        ("Mumbai", "A", "DELIVERED", 100.0), ("Mumbai", "B", "DELIVERED", 100.0),
        ("Mumbai", "C", "DELIVERED", 50.0), ("Mumbai", "C", "CANCELLED", 999.0),
    ], "city STRING, restaurant STRING, status STRING, total_amount DOUBLE")
    out = etl.top_restaurants(enriched, n=1).select("restaurant", "rank")
    assertDataFrameEqual(out, spark.createDataFrame([("A", 1), ("B", 1)], "restaurant STRING, rank INT"))


def test_enrich_keeps_unknown_restaurants(spark):
    orders = spark.createDataFrame([(1, 1), (2, 99)], "order_id INT, restaurant_id INT")
    rest = spark.createDataFrame([(1, "Biryani Junction", "Hyderabad", "Biryani")],
                                 "restaurant_id INT, name STRING, city STRING, cuisine STRING")
    out = etl.enrich(orders, rest)
    assert out.count() == 2
    assert out.filter("city IS NULL").count() == 1
    assertSchemaEqual(out.schema, StructType.fromDDL(
        "restaurant_id INT, order_id INT, city STRING, restaurant STRING"))


def test_read_raw_quarantines_malformed(spark, tmp_path):
    p = tmp_path / "orders"
    p.mkdir()
    (p / "o.csv").write_text(
        "order_id,order_ts,restaurant_id,customer_id,status,payment_method,items,total_amount,coupon,updated_at\n"
        "1,2026-03-01 12:00:00,1,9,DELIVERED,UPI,2,300.0,,2026-03-01 12:40:00\n"
        "2,2026-03-01 12:00:00,1,9,DELIVERED,UPI,two,300.0,,2026-03-01 12:40:00\n")
    raw = etl.read_raw(spark, str(p)).cache()
    good, bad = etl.split_bad(raw)
    assert good.count() == 1 and bad.count() == 1
    assert bad.collect()[0].problem == "unparseable"
