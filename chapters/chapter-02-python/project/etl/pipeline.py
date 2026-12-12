"""Entry point: python -m etl.pipeline --config config.json [--dry-run] [--log-level DEBUG]"""

from __future__ import annotations

import argparse
import logging
import sys
import time
import uuid
from datetime import datetime, timezone

from .config import ConfigError, PipelineConfig
from .extract import read_csv_rows, read_customers
from .load import connect, quality_checks, upsert_customers, upsert_orders, write_json_atomic, write_rejects
from .transform import transform_orders

logger = logging.getLogger("etl")


class DataQualityError(Exception):
    """Raised when the data is too bad to load (reject rate too high, or failed checks)."""


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        stream=sys.stdout,
        force=True,
    )


def run(config: PipelineConfig, *, dry_run: bool = False) -> dict:
    """Run the pipeline once and return the run summary. Safe to rerun (idempotent upserts)."""
    run_id = uuid.uuid4().hex[:8]
    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    logger.info("run %s started (dry_run=%s)", run_id, dry_run)

    customers = read_customers(config.customers_path)
    known_ids = {c["customer_id"] for c in customers}

    result = transform_orders(
        read_csv_rows(config.orders_path),
        valid_statuses=config.valid_statuses,
        date_formats=config.date_formats,
        known_customers=known_ids,
    )
    logger.info("orders: read=%d clean=%d rejected=%d duplicates_removed=%d",
                result.rows_read, len(result.clean), len(result.rejects), result.duplicates_removed)
    for r in result.rejects:
        logger.warning("rejected line %s (order_id=%s): %s", r["line"], r.get("order_id"), r["errors"])

    write_rejects(config.rejects_path, result.rejects)

    summary = {
        "run_id": run_id,
        "started_at": started.isoformat(),
        "dry_run": dry_run,
        "rows_read": result.rows_read,
        "rows_clean": len(result.clean),
        "rows_rejected": len(result.rejects),
        "duplicates_removed": result.duplicates_removed,
        "reject_rate": round(result.reject_rate, 4),
        "rows_loaded": 0,
        "status": "running",
    }

    try:
        if result.reject_rate > config.reject_threshold:
            raise DataQualityError(
                f"reject rate {result.reject_rate:.1%} exceeds threshold {config.reject_threshold:.0%}")

        if not dry_run:
            loaded_at = started.isoformat()
            with connect(config.db_path) as conn:          # one transaction: all or nothing
                upsert_customers(conn, customers)
                summary["rows_loaded"] = upsert_orders(conn, result.clean, loaded_at)
                problems = quality_checks(conn)
                if problems:
                    raise DataQualityError("; ".join(problems))   # → rollback, nothing is committed
        summary["status"] = "success"
        return summary
    except Exception as e:
        summary["status"] = "failed"
        summary["error"] = str(e)
        raise
    finally:
        summary["finished_at"] = datetime.now(timezone.utc).isoformat()
        summary["seconds"] = round(time.perf_counter() - t0, 3)
        write_json_atomic(config.summary_path, summary)
        logger.info("run %s finished: status=%s loaded=%d in %.3fs",
                    run_id, summary["status"], summary["rows_loaded"], summary["seconds"])


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Load orders and customers into SQLite")
    p.add_argument("--config", default="config.json", help="path to the JSON config")
    p.add_argument("--dry-run", action="store_true", help="validate only; don't write to the database")
    p.add_argument("--log-level", default=None, help="override the config log level (DEBUG, INFO…)")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        config = PipelineConfig.from_file(args.config)
    except ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
    setup_logging(args.log_level or config.log_level)
    try:
        run(config, dry_run=args.dry_run)
    except DataQualityError as e:
        logger.error("data quality failure: %s", e)
        return 1
    except Exception:
        logger.exception("pipeline crashed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
