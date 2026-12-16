"""Publish: copy silver Delta tables to Parquet snapshots the warehouse (DuckDB + dbt) reads.

Why a copy? The warehouse here is a separate engine, like loading a lakehouse
into Snowflake or BigQuery. Each snapshot records the Delta version it came
from (manifest.json), so every warehouse number can be traced to a lake version.
On a real platform you'd often skip the copy: Snowflake/BigQuery read Delta or
Iceberg directly, and DuckDB has delta_scan().
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone

from delta.tables import DeltaTable

from pipeline.common import CFG, ROOT, SILVER, delta_exists

TABLES = ["orders", "restaurants", "customers_scd2", "events", "events_quarantine", "ratings", "ratings_quarantine"]


def run(spark) -> dict:
    exports = ROOT / CFG["exports_dir"]
    manifest, counts = {}, {}
    for t in TABLES:
        src = SILVER / t
        if not delta_exists(src):
            continue
        version = DeltaTable.forPath(spark, str(src)).history(1).collect()[0]["version"]
        df = spark.read.format("delta").option("versionAsOf", version).load(str(src))
        tmp, dst = exports / f".{t}_tmp", exports / t
        df.coalesce(1).write.mode("overwrite").parquet(str(tmp))
        if dst.exists():
            shutil.rmtree(dst)
        tmp.rename(dst)                                  # swap in the new snapshot in one step
        counts[t] = df.count()
        manifest[t] = {"delta_version": version, "rows": counts[t]}
    (exports / "manifest.json").write_text(json.dumps(
        {"published_at": datetime.now(timezone.utc).isoformat(), "tables": manifest}, indent=2))
    return counts
