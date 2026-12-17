"""CDC helpers shared by labs 10-12 and the mini project.

SourceDB: a SQLite "operational" restaurants table. Triggers write every insert/update/delete to a changelog with
an increasing log sequence number (LSN): the same information a database's write-ahead log (Postgres WAL, MySQL
binlog) holds, which is what Debezium reads. That lets the labs compare query-based and log-based CDC without
running Postgres + Debezium.
"""
import json
import sqlite3
import time
from pathlib import Path

DEBEZIUM_SCHEMA = """op STRING, ts_ms LONG,
  before STRUCT<restaurant_id: INT, name: STRING, city: STRING, rating: DOUBLE, updated_at: STRING>,
  after  STRUCT<restaurant_id: INT, name: STRING, city: STRING, rating: DOUBLE, updated_at: STRING>,
  source STRUCT<db: STRING, table: STRING, lsn: LONG>"""


class SourceDB:
    def __init__(self, path):
        self.path = Path(path)
        if self.path.exists():
            self.path.unlink()
        self.con = sqlite3.connect(self.path)
        self.con.executescript("""
            CREATE TABLE restaurants (restaurant_id INTEGER PRIMARY KEY, name TEXT, city TEXT, rating REAL, updated_at TEXT);
            CREATE TABLE changelog (lsn INTEGER PRIMARY KEY AUTOINCREMENT, op TEXT, restaurant_id INTEGER,
                                    before TEXT, after TEXT, ts_ms INTEGER);
            CREATE TRIGGER t_ins AFTER INSERT ON restaurants BEGIN
              INSERT INTO changelog(op, restaurant_id, before, after, ts_ms) VALUES ('c', NEW.restaurant_id, NULL,
                json_object('restaurant_id', NEW.restaurant_id, 'name', NEW.name, 'city', NEW.city, 'rating', NEW.rating, 'updated_at', NEW.updated_at),
                CAST(strftime('%s','now') AS INTEGER) * 1000);
            END;
            CREATE TRIGGER t_upd AFTER UPDATE ON restaurants BEGIN
              INSERT INTO changelog(op, restaurant_id, before, after, ts_ms) VALUES ('u', NEW.restaurant_id,
                json_object('restaurant_id', OLD.restaurant_id, 'name', OLD.name, 'city', OLD.city, 'rating', OLD.rating, 'updated_at', OLD.updated_at),
                json_object('restaurant_id', NEW.restaurant_id, 'name', NEW.name, 'city', NEW.city, 'rating', NEW.rating, 'updated_at', NEW.updated_at),
                CAST(strftime('%s','now') AS INTEGER) * 1000);
            END;
            CREATE TRIGGER t_del AFTER DELETE ON restaurants BEGIN
              INSERT INTO changelog(op, restaurant_id, before, after, ts_ms) VALUES ('d', OLD.restaurant_id,
                json_object('restaurant_id', OLD.restaurant_id, 'name', OLD.name, 'city', OLD.city, 'rating', OLD.rating, 'updated_at', OLD.updated_at),
                NULL, CAST(strftime('%s','now') AS INTEGER) * 1000);
            END;
        """)
        self.con.commit()
        self.tick = 0

    def _ts(self):
        self.tick += 1
        return f"2026-03-01 10:{self.tick // 60:02d}:{self.tick % 60:02d}"

    def insert(self, rid, name, city, rating):
        self.con.execute("INSERT INTO restaurants VALUES (?,?,?,?,?)", (rid, name, city, rating, self._ts()))
        self.con.commit()

    def update(self, rid, **cols):
        sets = ", ".join(f"{k} = ?" for k in cols) + ", updated_at = ?"
        self.con.execute(f"UPDATE restaurants SET {sets} WHERE restaurant_id = ?", (*cols.values(), self._ts(), rid))
        self.con.commit()

    def delete(self, rid):
        self.con.execute("DELETE FROM restaurants WHERE restaurant_id = ?", (rid,))
        self.con.commit()

    def snapshot(self):
        return {r[0]: r[1:] for r in self.con.execute("SELECT restaurant_id, name, city, rating FROM restaurants ORDER BY 1")}

    # ---- query-based CDC: poll the table for rows changed since the last watermark
    def poll_changed_since(self, watermark):
        return self.con.execute("SELECT restaurant_id, name, city, rating, updated_at FROM restaurants WHERE updated_at > ? ORDER BY updated_at",
                                (watermark,)).fetchall()

    # ---- log-based CDC: read the change log since the last LSN, as Debezium-style envelopes
    def debezium_events(self, after_lsn=0):
        out = []
        for lsn, op, rid, before, after, ts in self.con.execute(
                "SELECT lsn, op, restaurant_id, before, after, ts_ms FROM changelog WHERE lsn > ? ORDER BY lsn", (after_lsn,)):
            out.append({"key": rid, "value": {"op": op, "ts_ms": ts,
                                              "before": json.loads(before) if before else None,
                                              "after": json.loads(after) if after else None,
                                              "source": {"db": "foodrun", "table": "restaurants", "lsn": lsn}}})
        return out


def publish_debezium(topic, events, tombstones=True):
    """Produce envelopes keyed by primary key; after a delete also send a tombstone (null value), like Debezium,
    so a compacted topic can forget the key."""
    from confluent_kafka import Producer
    from common import BOOTSTRAP
    p = Producer({"bootstrap.servers": BOOTSTRAP, "enable.idempotence": True, "partitioner": "murmur2_random", "log_level": 2})
    for e in events:
        p.produce(topic, key=json.dumps({"restaurant_id": e["key"]}), value=json.dumps(e["value"]))
        if tombstones and e["value"]["op"] == "d":
            p.produce(topic, key=json.dumps({"restaurant_id": e["key"]}), value=None)
    p.flush()


def apply_cdc_batch(spark, batch_df, target_path):
    """MERGE a micro-batch of Debezium envelopes into a Delta table (SCD type 1: current state).
    - tombstones (null value) are skipped
    - per key keep only the change with the highest LSN in this batch (handles several changes per batch)
    - delete when op = 'd'; update only if the change is newer than what the target has; insert otherwise
    """
    from delta.tables import DeltaTable
    from pyspark.sql import Window, functions as F

    ch = (batch_df.filter("value IS NOT NULL")
          .select(F.from_json(F.col("value").cast("string"), DEBEZIUM_SCHEMA).alias("e")).select("e.*")
          .select("op", F.col("source.lsn").alias("lsn"),
                  F.coalesce("after.restaurant_id", "before.restaurant_id").alias("restaurant_id"),
                  "after.name", "after.city", "after.rating", "after.updated_at"))
    latest = ch.withColumn("rn", F.row_number().over(Window.partitionBy("restaurant_id").orderBy(F.desc("lsn")))).filter("rn = 1").drop("rn")
    if not DeltaTable.isDeltaTable(spark, str(target_path)):
        (latest.filter("op != 'd'").drop("op").write.format("delta")
               .option("delta.enableChangeDataFeed", "true").save(str(target_path)))
        return
    (DeltaTable.forPath(spark, str(target_path)).alias("t")
       .merge(latest.alias("s"), "t.restaurant_id = s.restaurant_id")
       .whenMatchedDelete(condition="s.op = 'd' AND s.lsn > t.lsn")
       .whenMatchedUpdate(condition="s.op != 'd' AND s.lsn > t.lsn",
                          set={c: f"s.{c}" for c in ["lsn", "name", "city", "rating", "updated_at"]})
       .whenNotMatchedInsert(condition="s.op != 'd'",
                             values={c: f"s.{c}" for c in ["restaurant_id", "lsn", "name", "city", "rating", "updated_at"]})
       .execute())
