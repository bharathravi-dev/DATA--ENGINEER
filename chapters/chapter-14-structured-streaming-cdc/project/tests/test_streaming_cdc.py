"""Tests for Chapter 14 helpers. No Kafka needed: CDC batches are built as DataFrames with a `value` column,
streaming logic is tested with a file source + trigger(availableNow=True)."""
import json
from datetime import datetime

from pipeline.cdc import SourceDB, apply_cdc_batch
from pipeline.foodrun_streaming import Simulator


def env(op, lsn, rid, after=None, before=None):
    return json.dumps({"op": op, "ts_ms": 0, "before": before, "after": after,
                       "source": {"db": "t", "table": "restaurants", "lsn": lsn}})


def row(rid, name="R", city="Pune", rating=4.0):
    return {"restaurant_id": rid, "name": name, "city": city, "rating": rating, "updated_at": "x"}


def batch(spark, values):
    return spark.createDataFrame([(v,) for v in values], "value STRING")


def table(spark, path):
    return {r.restaurant_id: (r.city, r.rating) for r in spark.read.format("delta").load(path).collect()}


def test_source_db_log_has_every_change_in_order(tmp_path):
    db = SourceDB(tmp_path / "s.db")
    db.insert(1, "A", "Pune", 4.0)
    db.update(1, rating=4.5)
    db.delete(1)
    ev = [e["value"] for e in db.debezium_events()]
    assert [e["op"] for e in ev] == ["c", "u", "d"]
    assert [e["source"]["lsn"] for e in ev] == [1, 2, 3]
    assert ev[1]["before"]["rating"] == 4.0 and ev[1]["after"]["rating"] == 4.5
    assert ev[2]["after"] is None and db.snapshot() == {}
    assert db.debezium_events(after_lsn=2)[0]["value"]["op"] == "d"


def test_first_batch_keeps_latest_change_per_key(spark, tmp_path):
    p = str(tmp_path / "dim")
    apply_cdc_batch(spark, batch(spark, [env("c", 1, 1, row(1, rating=4.0)), env("u", 2, 1, row(1, rating=4.8)),
                                         env("c", 3, 2, row(2)), env("d", 4, 2, before=row(2))]), p)
    assert table(spark, p) == {1: ("Pune", 4.8)}


def test_stale_events_and_tombstones_are_ignored(spark, tmp_path):
    p = str(tmp_path / "dim")
    apply_cdc_batch(spark, batch(spark, [env("c", 1, 1, row(1, rating=4.0)), env("u", 5, 1, row(1, rating=4.9))]), p)
    apply_cdc_batch(spark, batch(spark, [env("u", 3, 1, row(1, rating=1.0)), None]), p)   # older LSN + tombstone
    assert table(spark, p) == {1: ("Pune", 4.9)}


def test_delete_then_reinsert(spark, tmp_path):
    p = str(tmp_path / "dim")
    apply_cdc_batch(spark, batch(spark, [env("c", 1, 1, row(1)), env("c", 2, 2, row(2))]), p)
    apply_cdc_batch(spark, batch(spark, [env("d", 3, 1, before=row(1)), env("u", 4, 2, row(2, city="Delhi"))]), p)
    assert table(spark, p) == {2: ("Delhi", 4.0)}
    apply_cdc_batch(spark, batch(spark, [env("c", 5, 1, row(1, city="Mumbai"))]), p)
    assert table(spark, p) == {1: ("Mumbai", 4.0), 2: ("Delhi", 4.0)}


def test_truth_gold_counts_only_closed_windows(tmp_path):
    sim = Simulator(tmp_path / "s.db")
    sim.truth_orders = {1: ("Pune", 100.0, datetime(2026, 3, 1, 12, 1)), 2: ("Pune", 50.0, datetime(2026, 3, 1, 12, 14, 59)),
                        3: ("Pune", 10.0, datetime(2026, 3, 1, 12, 15)), 4: ("Delhi", 7.0, datetime(2026, 3, 1, 12, 40))}
    g = sim.truth_gold(final_watermark=datetime(2026, 3, 1, 12, 35))
    assert g == {(datetime(2026, 3, 1, 12, 0), "Pune"): (2, 150.0), (datetime(2026, 3, 1, 12, 15), "Pune"): (1, 10.0)}


def test_watermark_dedup_drops_duplicates_and_late_rows(spark, tmp_path):
    src, out, ck = tmp_path / "in", str(tmp_path / "out"), str(tmp_path / "ck")
    src.mkdir()

    def drop(name, rows):
        (src / name).write_text("\n".join(json.dumps(r) for r in rows))

    def run():
        (spark.readStream.schema("order_id LONG, event_time TIMESTAMP").json(str(src))
         .withWatermark("event_time", "10 minutes").dropDuplicatesWithinWatermark(["order_id"])
         .writeStream.format("delta").option("checkpointLocation", ck).trigger(availableNow=True)
         .start(out).awaitTermination())

    drop("1.json", [{"order_id": 1, "event_time": "2026-03-01 12:00:00"}, {"order_id": 1, "event_time": "2026-03-01 12:00:00"},
                    {"order_id": 2, "event_time": "2026-03-01 12:30:00"}])
    run()
    drop("2.json", [{"order_id": 2, "event_time": "2026-03-01 12:30:00"},      # duplicate across batches
                    {"order_id": 3, "event_time": "2026-03-01 12:05:00"},      # older than watermark 12:20 -> late
                    {"order_id": 4, "event_time": "2026-03-01 12:25:00"}])
    run()
    assert sorted(r.order_id for r in spark.read.format("delta").load(out).collect()) == [1, 2, 4]
