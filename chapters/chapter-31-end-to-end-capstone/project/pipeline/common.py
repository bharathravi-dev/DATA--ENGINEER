"""Shared helpers: settings, paths, the Spark session (Delta + Kafka), run logging."""
from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text())
LAKE = ROOT / CFG["lake_dir"]
BRONZE, SILVER, CHECKPOINTS, RUNS = LAKE / "bronze", LAKE / "silver", LAKE / "_checkpoints", LAKE / "_runs"
SPARK_VERSION = "4.0.1"


def env(name_key: str, default: str) -> str:
    """Read a setting whose *value* lives in an environment variable named in settings.yaml."""
    section, key = name_key.split(".")
    return os.environ.get(CFG[section][key], default)


PG_DSN = env("postgres.dsn_env", "postgresql://foodrun:foodrun@localhost:5433/foodrun")
KAFKA = env("kafka.bootstrap_env", "localhost:9092")


def spark():
    """Local Spark with Delta Lake and the Kafka source. Jars come from Maven on first run."""
    from delta import configure_spark_with_delta_pip
    from pyspark.sql import SparkSession

    b = (SparkSession.builder.appName("foodrun-capstone").master(os.environ.get("SPARK_MASTER", "local[4]"))
         .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
         .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
         .config("spark.sql.session.timeZone", "UTC")
         .config("spark.sql.shuffle.partitions", "4")
         .config("spark.ui.enabled", "false")
         .config("spark.ui.showConsoleProgress", "false")
         .config("spark.databricks.delta.schema.autoMerge.enabled", "false"))
    s = configure_spark_with_delta_pip(
        b, extra_packages=[f"org.apache.spark:spark-sql-kafka-0-10_2.13:{SPARK_VERSION}"]).getOrCreate()
    s.sparkContext.setLogLevel("ERROR")
    return s


def delta_exists(path: Path) -> bool:
    return (path / "_delta_log").exists()


@contextmanager
def task_log(run_id: str, task: str, metrics: dict):
    """Times a task and appends one JSON line to lake/_runs/<run_id>.jsonl (simple observability)."""
    RUNS.mkdir(parents=True, exist_ok=True)
    t0, status, err = time.time(), "success", None
    try:
        yield metrics
    except Exception as e:  # noqa: BLE001
        status, err = "failed", f"{type(e).__name__}: {e}"[:500]
        raise
    finally:
        rec = {"run_id": run_id, "task": task, "status": status, "seconds": round(time.time() - t0, 2),
               "metrics": metrics, "error": err}
        with open(RUNS / f"{run_id}.jsonl", "a") as fh:
            fh.write(json.dumps(rec, default=str) + "\n")
