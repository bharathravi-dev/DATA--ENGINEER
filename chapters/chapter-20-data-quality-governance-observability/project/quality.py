"""A small expectations engine with the three actions Databricks DLT / Lakeflow pipelines use:
  warn  keep the row, count the violation          (@dlt.expect)
  drop  send the row to quarantine with the reason  (@dlt.expect_or_drop, plus a quarantine table)
  fail  stop the batch                              (@dlt.expect_or_fail)
Rules are SQL boolean expressions evaluated in DuckDB, so the same idea ports to Spark SQL."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    name: str
    condition: str          # true = good row
    action: str = "drop"    # warn | drop | fail


class BatchFailed(Exception):
    pass


def apply_rules(con, source_sql, rules, key="order_id", batch_id="batch"):
    """Evaluate rules row by row. Returns (valid_relation_name, quarantine_relation_name, metrics).
    Duplicates of `key` beyond the first are quarantined too (reason 'duplicate_key')."""
    checks = ",\n".join(f"  ({r.condition}) IS NOT TRUE AS \"{r.name}\"" for r in rules)
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE _checked AS
        SELECT s.*, {checks.strip()},
               row_number() OVER (PARTITION BY {key} ORDER BY ordered_at) > 1 AS duplicate_key
        FROM ({source_sql}) s""")
    total = con.execute("SELECT count(*) FROM _checked").fetchone()[0]
    metrics = {"batch_id": batch_id, "rows_in": total, "violations": {}}
    for r in list(rules) + [Rule("duplicate_key", "", "drop")]:
        n = con.execute(f'SELECT count(*) FROM _checked WHERE "{r.name}"').fetchone()[0]
        metrics["violations"][r.name] = {"action": r.action, "rows": n}
        if r.action == "fail" and n:
            raise BatchFailed(f"rule '{r.name}' failed on {n} of {total} rows: batch {batch_id} stopped, nothing written")
    drop_names = [r.name for r in rules if r.action == "drop"] + ["duplicate_key"]
    any_drop = " OR ".join(f'"{n}"' for n in drop_names)
    reasons = ", ".join(f"CASE WHEN \"{n}\" THEN '{n}' END" for n in drop_names)
    cols = [c for c in con.execute("SELECT * FROM _checked LIMIT 0").fetchdf().columns
            if c not in [r.name for r in rules] + ["duplicate_key"]]
    col_list = ", ".join(cols)
    con.execute(f"CREATE OR REPLACE TEMP TABLE _valid AS SELECT {col_list} FROM _checked WHERE NOT ({any_drop})")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE _quarantine AS
        SELECT {col_list}, list_filter([{reasons}], lambda x: x IS NOT NULL) AS reasons,
               '{batch_id}' AS batch_id, now() AS quarantined_at
        FROM _checked WHERE {any_drop}""")
    metrics["rows_valid"] = con.execute("SELECT count(*) FROM _valid").fetchone()[0]
    metrics["rows_quarantined"] = con.execute("SELECT count(*) FROM _quarantine").fetchone()[0]
    return "_valid", "_quarantine", metrics


ORDER_RULES = [
    Rule("order_id_present", "order_id IS NOT NULL", "fail"),
    Rule("amount_positive", "amount > 0", "drop"),
    Rule("status_valid", "status IN ('delivered','cancelled','refunded')", "drop"),
    Rule("city_present", "city IS NOT NULL", "drop"),
    Rule("delivery_after_order", "delivered_at IS NULL OR delivered_at >= ordered_at", "warn"),
]
