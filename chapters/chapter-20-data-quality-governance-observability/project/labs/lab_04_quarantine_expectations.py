"""Lab 04: the quarantine pattern with warn / drop / fail expectations (the DLT model), then reprocessing
quarantined rows after the upstream fix."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import WORK, con, title  # noqa: E402
from quality import ORDER_RULES, BatchFailed, Rule, apply_rules  # noqa: E402

c = con()
silver, quar = WORK / "lab04" / "silver_orders", WORK / "lab04" / "quarantine_orders"
for p in (silver, quar):
    p.mkdir(parents=True, exist_ok=True)

title("1. rules")
for r in ORDER_RULES:
    print(f"  {r.action:4s}  {r.name:22s} {r.condition}")
print("  drop  duplicate_key          first row per order_id wins")

title("2. load three days: valid rows to silver, bad rows to quarantine with reasons")
for d in ["2026-03-02", "2026-03-03", "2026-03-04"]:
    v, q, m = apply_rules(c, f"SELECT * EXCLUDE (order_date) FROM orders WHERE order_date = '{d}'", ORDER_RULES,
                          batch_id=f"orders_{d}")
    c.execute(f"COPY {v} TO '{silver}/{d}.parquet' (FORMAT parquet)")        # overwrite per day = idempotent
    c.execute(f"COPY {q} TO '{quar}/{d}.parquet' (FORMAT parquet)")
    viol = {k: x["rows"] for k, x in m["violations"].items() if x["rows"]}
    print(f"  {d}: in {m['rows_in']:5d}  valid {m['rows_valid']:5d}  quarantined {m['rows_quarantined']:4d}  violations {viol}")

title("3. quarantine is a table you can query")
print(c.sql(f"""SELECT batch_id, reasons, count(*) AS rows FROM read_parquet('{quar}/*.parquet')
               GROUP BY ALL ORDER BY batch_id, rows DESC""").df().to_string(index=False))
print(c.sql(f"SELECT order_id, city, amount, reasons FROM read_parquet('{quar}/2026-03-03.parquet') LIMIT 3").df().to_string(index=False))

title("4. a fail rule stops the whole batch")
try:
    apply_rules(c, "SELECT * EXCLUDE (order_date) FROM orders WHERE order_date = '2026-03-02'",
                ORDER_RULES + [Rule("row_count_sane", "(SELECT count(*) FROM orders WHERE order_date='2026-03-02') > 5000", "fail")],
                batch_id="orders_2026-03-02")
except BatchFailed as e:
    print(f"  BatchFailed: {e}")
print("  Use fail for 'the whole batch is wrong' (schema broken, empty file, key missing),")
print("  drop for 'this row is wrong', warn for 'suspicious but usable' (tracked, not blocking).")

title("5. upstream fixes the sign bug: reprocess the quarantined 2026-03-03 rows")
fixed_sql = f"""SELECT * EXCLUDE (reasons, batch_id, quarantined_at, amount), abs(amount) AS amount
                FROM read_parquet('{quar}/2026-03-03.parquet') WHERE list_contains(reasons, 'amount_positive')"""
c.execute(f"CREATE OR REPLACE TEMP TABLE fixed AS SELECT order_id, customer_id, restaurant_id, city, amount, status, "
          f"ordered_at, delivered_at FROM ({fixed_sql})")
v, q, m = apply_rules(c, "SELECT * FROM fixed", ORDER_RULES, batch_id="reprocess_2026-03-03")
print(f"  reprocessed {m['rows_in']} rows: {m['rows_valid']} now valid, {m['rows_quarantined']} still quarantined")
# merge by key (not a blind append), so running the reprocess twice can't create duplicates
c.execute(f"""COPY (SELECT * FROM (SELECT * FROM read_parquet('{silver}/2026-03-03.parquet')
                                   UNION ALL BY NAME SELECT * FROM {v})
                   QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY ordered_at) = 1) TO '{silver}/2026-03-03.parquet.tmp' (FORMAT parquet)""")
Path(f"{silver}/2026-03-03.parquet.tmp").replace(f"{silver}/2026-03-03.parquet")
dups = c.sql(f"SELECT count(*) - count(DISTINCT order_id) FROM read_parquet('{silver}/2026-03-03.parquet')").fetchone()[0]
total = c.sql(f"SELECT count(*), round(sum(amount),2) FROM read_parquet('{silver}/2026-03-03.parquet')").fetchone()
print(f"  silver 2026-03-03 now {total[0]} rows, revenue {total[1]:,}, duplicate order_ids {dups}")
print("  Keep the quarantine rows (with a reprocessed flag) for audit; alert when the quarantine rate jumps.")
(WORK / "lab04" / "metrics.json").write_text(json.dumps(m, indent=2, default=str))
