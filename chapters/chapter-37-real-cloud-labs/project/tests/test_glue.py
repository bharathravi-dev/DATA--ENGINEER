import pytest

pyspark = pytest.importorskip("pyspark")


@pytest.fixture(scope="module")
def spark():
    from pyspark.sql import SparkSession
    s = (SparkSession.builder.master("local[2]").appName("t").config("spark.ui.enabled", "false")
         .config("spark.sql.shuffle.partitions", "4").config("spark.sql.session.timeZone", "UTC").getOrCreate())
    yield s
    s.stop()


def test_glue_silver_equals_reference(spark, data):
    from aws.glue.foodrun_silver_job import read_events, to_silver
    from common.reference import build_reference, connect
    silver, bad = to_silver(read_events(spark, str(data / "raw")))
    got = silver.toPandas().sort_values("order_id").reset_index(drop=True)
    want = build_reference(connect())["silver.orders"]
    assert len(got) == len(want) and bad.count() == 0
    assert (got.status.values == want.status.values).all()
    assert (got.order_date.astype(str).values == want.order_date.astype(str).values).all()


def test_glue_rejects_bad_rows(spark):
    from aws.glue.foodrun_silver_job import EVENT_SCHEMA, to_silver
    from decimal import Decimal
    from pyspark.sql import functions as F
    rows = [("e1", "o1", 1, 1, "placed", Decimal("100.00"), "2026-12-01 12:00:00", "2026-12-01 12:00:00", None),
            ("e2", "o1", 1, 1, "teleported", Decimal("100.00"), "2026-12-01 12:30:00", "2026-12-01 12:00:00", None),
            ("e3", "o2", 1, 1, "placed", Decimal("-5.00"), "2026-12-01 12:00:00", "2026-12-01 12:00:00", None)]
    df = spark.createDataFrame(rows, EVENT_SCHEMA)
    for c in ["event_ts", "placed_ts", "delivered_ts"]:
        df = df.withColumn(c, F.to_timestamp(c))
    silver, bad = to_silver(df)
    assert bad.count() == 2
    assert [r.status for r in silver.collect()] == ["placed"]
