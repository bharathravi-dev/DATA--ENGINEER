"""Command line entry point: foodrun-etl --input orders.csv [--dsn postgresql://...]

Configuration comes from flags or environment variables (12-factor style), never from code:
  FOODRUN_DSN   Postgres connection string (in production injected from a secret store)
  FOODRUN_ENV   dev | test | prod, only used in log lines
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from . import __version__
from .transform import daily_city_revenue, parse_orders

log = logging.getLogger("foodrun_etl")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="foodrun-etl")
    p.add_argument("--input", required=True, help="orders CSV file")
    p.add_argument("--dsn", default=os.environ.get("FOODRUN_DSN"), help="Postgres DSN (default: $FOODRUN_DSN)")
    p.add_argument("--dry-run", action="store_true", help="validate and aggregate, don't write")
    p.add_argument("--max-reject-ratio", type=float, default=0.05, help="fail if more rows than this are rejected")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s", stream=sys.stdout)
    env = os.environ.get("FOODRUN_ENV", "dev")
    text = Path(a.input).read_text()
    good, bad = parse_orders(text)
    total = len(good) + len(bad)
    ratio = len(bad) / total if total else 0
    agg = daily_city_revenue(good)
    log.info(
        json.dumps(
            {
                "event": "parsed",
                "env": env,
                "version": __version__,
                "input": a.input,
                "rows": total,
                "rejected": len(bad),
                "cells": len(agg),
            }
        )
    )
    if ratio > a.max_reject_ratio:
        log.error(json.dumps({"event": "too_many_rejects", "ratio": round(ratio, 4), "limit": a.max_reject_ratio}))
        return 2
    if a.dry_run:
        return 0
    if not a.dsn:
        log.error("no database: pass --dsn or set FOODRUN_DSN")
        return 1
    from .db import load

    n = load(a.dsn, agg)
    log.info(json.dumps({"event": "loaded", "env": env, "cells": n}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
