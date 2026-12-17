"""Lab 03: Soda Core checks (SodaCL) on DuckDB: volume, schema, completeness with warn/fail, uniqueness, validity,
referential integrity and freshness, run for three days."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from soda.scan import Scan  # noqa: E402

from common import HERE, con, title  # noqa: E402

checks = (HERE / "checks" / "soda" / "orders.yml").read_text()
title("1. the checks file: checks/soda/orders.yml")
print("  " + "\n  ".join(line for line in checks.splitlines() if line.strip().startswith("- ")))

c = con()
for d in ["2026-03-02", "2026-03-03", "2026-03-04"]:
    title(f"2. scan orders for {d}")
    c.execute(f"CREATE OR REPLACE TABLE orders_day AS SELECT * EXCLUDE (order_date) FROM orders WHERE order_date = '{d}'")
    s = Scan()
    s.set_scan_definition_name(f"orders_{d}")
    s.set_data_source_name("foodrun")
    s.add_duckdb_connection(c, "foodrun")
    s.add_variables({"NOW": f"{d}T23:59:59"})          # scan as of the end of that day
    s.add_sodacl_yaml_str(checks)
    exit_code = s.execute()
    for chk in s.get_scan_results()["checks"]:
        value = chk.get("diagnostics", {}).get("value")
        print(f"  {chk['outcome']:5s} {chk['name']}" + (f"  (value {value})" if value is not None else ""))
    print(f"  exit code {exit_code}  (0 all pass, 1 warnings, 2 failures, 3 errors)")

title("3. failed-rows samples help triage")
print(c.sql("SELECT order_id, ordered_at, delivered_at FROM orders_day WHERE delivered_at < ordered_at LIMIT 3").df().to_string(index=False))
print("\n  Soda Cloud (paid) adds anomaly detection, history and alerting; Soda Core runs the same checks for free.")
