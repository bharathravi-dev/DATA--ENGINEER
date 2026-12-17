"""Lab 06: using AI assistants for SQL safely. A schema-aware prompt, then four "assistant" answers to the same
question (as an LLM might return them), each pushed through a validation harness: parse, schema check (catches
hallucinated columns), read-only check, run, and a test against an independently computed answer."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb  # noqa: E402
import pandas as pd  # noqa: E402
import sqlglot  # noqa: E402
from sqlglot import exp  # noqa: E402
from sqlglot.optimizer.qualify import qualify  # noqa: E402

from common import title  # noqa: E402

con = duckdb.connect()
con.execute("""CREATE TABLE orders AS SELECT * FROM (VALUES
  (1, 10, 'Pune',   450.0, 'delivered', TIMESTAMP '2026-03-01 12:10:00'),
  (2, 11, 'Pune',   300.0, 'delivered', TIMESTAMP '2026-03-02 13:00:00'),
  (3, 10, 'Delhi',  700.0, 'delivered', TIMESTAMP '2026-03-31 21:30:00'),
  (4, 12, 'Delhi',  250.0, 'cancelled', TIMESTAMP '2026-03-05 19:00:00'),
  (5, 13, 'Mumbai', 520.0, 'delivered', TIMESTAMP '2026-04-01 00:05:00'),
  (6, 11, 'Pune',   180.0, 'delivered', TIMESTAMP '2026-03-15 20:45:00'))
  t(order_id, customer_id, city, amount, status, ordered_at)""")
con.execute("""CREATE TABLE delivery_attempts AS SELECT * FROM (VALUES
  (1, 1, 'failed'), (1, 2, 'delivered'), (2, 1, 'delivered'), (3, 1, 'delivered'), (6, 1, 'failed'), (6, 2, 'delivered'))
  t(order_id, attempt, outcome)""")
SCHEMA = {"orders": {"order_id": "INT", "customer_id": "INT", "city": "TEXT", "amount": "DOUBLE", "status": "TEXT",
                     "ordered_at": "TIMESTAMP"},
          "delivery_attempts": {"order_id": "INT", "attempt": "INT", "outcome": "TEXT"}}
QUESTION = "Delivered revenue and distinct customers per city for March 2026"

title("1. the prompt: schema, rules and the question")
schema_txt = "\n".join(f"  {t}({', '.join(f'{c} {ty}' for c, ty in cols.items())})" for t, cols in SCHEMA.items())
print(f"""  You write DuckDB SQL. Use only these tables and columns:
{schema_txt}
  Rules: SELECT only. status values are lower case ('delivered', 'cancelled', 'refunded').
  ordered_at is a timestamp; filter months with >= start AND < next month start.
  One row per order in orders; delivery_attempts has several rows per order.
  Question: {QUESTION}. Return only SQL.""")

CANDIDATES = {
    "A": """SELECT city, round(sum(amount), 2) AS revenue, count(DISTINCT customer_id) AS customers
            FROM orders WHERE status = 'delivered' AND ordered_at >= '2026-03-01' AND ordered_at < '2026-04-01'
            GROUP BY city ORDER BY city""",
    "B": """SELECT o.city, round(sum(o.amount), 2) AS revenue, count(DISTINCT o.customer_id) AS customers
            FROM orders o JOIN delivery_attempts d ON d.order_id = o.order_id
            WHERE o.status = 'delivered' AND o.ordered_at >= '2026-03-01' AND o.ordered_at < '2026-04-01'
            GROUP BY o.city ORDER BY o.city""",
    "C": """SELECT city, sum(total_amount) AS revenue, count(DISTINCT customer_id) AS customers
            FROM orders WHERE status = 'delivered' AND month(ordered_at) = 3 GROUP BY city""",
    "D": """SELECT city, round(sum(amount), 2) AS revenue, count(DISTINCT customer_id) AS customers
            FROM orders WHERE status = 'Delivered' AND ordered_at BETWEEN '2026-03-01' AND '2026-03-31'
            GROUP BY city ORDER BY city""",
    "E": """DELETE FROM orders WHERE status = 'cancelled'""",
}

# The test oracle: computed independently in pandas, not by asking the model again.
df = con.sql("SELECT * FROM orders").df()
m = df[(df.status == "delivered") & (df.ordered_at >= "2026-03-01") & (df.ordered_at < "2026-04-01")]
EXPECTED = {r.city: (round(r.amount, 2), r.customer_id) for r in
            m.groupby("city").agg(amount=("amount", "sum"), customer_id=("customer_id", "nunique")).reset_index().itertuples()}


def validate(sql):
    try:
        tree = sqlglot.parse_one(sql, read="duckdb")
    except sqlglot.errors.ParseError as e:
        return f"REJECT parse error: {str(e)[:60]}"
    if not isinstance(tree, exp.Select):
        return f"REJECT not read-only: {type(tree).__name__} statement"
    try:
        qualify(tree, schema=SCHEMA, dialect="duckdb")
    except sqlglot.errors.OptimizeError as e:
        return f"REJECT schema check: {e}"
    rows = con.sql(sql).fetchall()
    got = {r[0]: (float(r[1]), r[2]) for r in rows}
    if got != EXPECTED:
        return f"FAIL test: got {got}, expected {EXPECTED}"
    return "PASS"


title("2. validate every candidate")
for name, sql in CANDIDATES.items():
    print(f"  {name}: {validate(sql)}")
print("""
  A  correct.
  B  join fan-out: orders 1 and 6 have two delivery attempts, so their amounts are counted twice (Pune 1,560 vs 930).
     Runs fine, looks plausible: only a test against known numbers catches it.
  C  hallucinated column total_amount: caught by the schema check before anything runs. (Its month(ordered_at) = 3
     would also include March of every year.)
  D  'Delivered' never matches (values are lower case) and BETWEEN ... '2026-03-31' drops orders after midnight
     on the 31st: the result is empty, so the test fails.
  E  not a SELECT: refused. Give the assistant a read-only role too; the harness is not the only defence.""")

title("3. the habits that make assistants safe and useful")
print("""  - Give schema, sample values and rules in the prompt (or connect the assistant to the catalog: Databricks
    Assistant / Genie, Snowflake Cortex Analyst, Amazon Q in QuickSight / Redshift, GitHub Copilot in the IDE).
  - Never run generated SQL with write permissions; review it like a junior's pull request.
  - Test against numbers you trust (a reconciliation total, a hand-computed small case, a dbt test).
  - Ask for an explanation of the query and for the edge cases it handles (nulls, time zones, duplicates).
  - The same applies to PySpark: generated code that runs is not code that's right; unit-test it (Ch 9).""")
