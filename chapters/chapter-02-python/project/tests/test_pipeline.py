"""Integration tests: run the whole pipeline against temporary files and a temporary SQLite database."""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

import pytest

from etl.config import ConfigError, PipelineConfig
from etl.pipeline import DataQualityError, main, run

PRACTICE_CONFIG = Path(__file__).resolve().parents[1] / "config.json"


def count_orders(db_path: Path) -> int:
    with sqlite3.connect(db_path) as conn:
        return conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]


def test_happy_path_loads_all_rows(make_workspace, good_rows):
    config = PipelineConfig.from_file(make_workspace(good_rows))
    summary = run(config)
    assert summary["status"] == "success"
    assert summary["rows_loaded"] == 3
    assert count_orders(config.db_path) == 3
    saved = json.loads(config.summary_path.read_text())
    assert saved["status"] == "success" and saved["rows_read"] == 3


def test_rerun_is_idempotent(make_workspace, good_rows):
    config = PipelineConfig.from_file(make_workspace(good_rows))
    run(config)
    run(config)                                   # second run: same data, so no duplicates
    assert count_orders(config.db_path) == 3


def test_changed_source_row_is_updated(make_workspace, good_rows):
    config_path = make_workspace(good_rows)
    run(PipelineConfig.from_file(config_path))
    good_rows[2]["status"] = "DELIVERED"          # order 3 was SHIPPED, now DELIVERED
    config = PipelineConfig.from_file(make_workspace(good_rows))
    run(config)
    with sqlite3.connect(config.db_path) as conn:
        assert conn.execute("SELECT status FROM orders WHERE order_id = 3").fetchone()[0] == "DELIVERED"


def test_rejects_are_written_with_reasons(make_workspace, good_rows):
    rows = good_rows + [{"order_id": "4", "customer_id": "1", "order_date": "25/03/2026",
                         "amount": "100", "status": "DELIVERED"}]
    config = PipelineConfig.from_file(make_workspace(rows))
    summary = run(config)
    assert summary["rows_rejected"] == 1
    with open(config.rejects_path, newline="") as f:
        rejects = list(csv.DictReader(f))
    assert rejects[0]["order_id"] == "4"
    assert "unexpected format" in rejects[0]["errors"]


def test_high_reject_rate_fails_and_loads_nothing(make_workspace, good_rows):
    bad = [{"order_id": str(i), "customer_id": "1", "order_date": "bad", "amount": "1", "status": "DELIVERED"}
           for i in range(10, 14)]
    config = PipelineConfig.from_file(make_workspace(good_rows + bad, reject_threshold=0.2))
    with pytest.raises(DataQualityError, match="reject rate"):
        run(config)
    assert not config.db_path.exists()            # nothing was written
    assert json.loads(config.summary_path.read_text())["status"] == "failed"


def test_dry_run_writes_no_database(make_workspace, good_rows):
    config = PipelineConfig.from_file(make_workspace(good_rows))
    summary = run(config, dry_run=True)
    assert summary["status"] == "success" and summary["rows_loaded"] == 0
    assert not config.db_path.exists()


def test_unknown_customer_is_rejected(make_workspace, good_rows):
    rows = good_rows + [{"order_id": "5", "customer_id": "99", "order_date": "2026-03-01",
                         "amount": "100", "status": "DELIVERED"}]
    config = PipelineConfig.from_file(make_workspace(rows))
    summary = run(config)
    assert summary["rows_rejected"] == 1 and count_orders(config.db_path) == 3


def test_config_errors(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        PipelineConfig.from_file(tmp_path / "missing.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    with pytest.raises(ConfigError, match="not valid JSON"):
        PipelineConfig.from_file(bad)
    typo = tmp_path / "typo.json"
    typo.write_text(json.dumps({"orders_path": "a", "customers_path": "b", "db_path": "c",
                                "rejects_path": "d", "summary_path": "e", "reject_treshold": 0.1}))
    with pytest.raises(ConfigError, match="unknown config keys"):
        PipelineConfig.from_file(typo)


def test_env_var_overrides_config(make_workspace, good_rows):
    config = PipelineConfig.from_file(make_workspace(good_rows), env={"ETL_LOG_LEVEL": "debug",
                                                                     "ETL_REJECT_THRESHOLD": "0.1"})
    assert config.log_level == "DEBUG" and config.reject_threshold == 0.1


def test_practice_data_end_to_end(tmp_path):
    """Run on the real practice-data files (12 messy rows) with the DB redirected to a temp folder."""
    raw = json.loads(PRACTICE_CONFIG.read_text())
    base = PRACTICE_CONFIG.parent
    raw.update({
        "orders_path": str((base / raw["orders_path"]).resolve()),
        "customers_path": str((base / raw["customers_path"]).resolve()),
        "db_path": str(tmp_path / "w.db"),
        "rejects_path": str(tmp_path / "rejects.csv"),
        "summary_path": str(tmp_path / "summary.json"),
    })
    cfg_path = tmp_path / "config.json"
    cfg_path.write_text(json.dumps(raw))

    assert main(["--config", str(cfg_path)]) == 0
    summary = json.loads((tmp_path / "summary.json").read_text())
    assert summary["rows_read"] == 12
    assert summary["rows_clean"] == 8
    assert summary["rows_rejected"] == 3
    assert summary["duplicates_removed"] == 1
    with sqlite3.connect(tmp_path / "w.db") as conn:
        revenue = dict(conn.execute(
            "SELECT status, SUM(amount) FROM orders GROUP BY status").fetchall())
    assert revenue == {"CANCELLED": 7000, "DELIVERED": 166200, "SHIPPED": 7000}
