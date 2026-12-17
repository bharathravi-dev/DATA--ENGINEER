"""Plain-Python helpers used by the Chapter 16 DAGs (kept out of DAG files so they're easy to unit test).

Not a DAG file: the DAG processor skips files that don't mention both 'airflow' and 'dag' ... this docstring says
both words, so .airflowignore lists this file explicitly.
"""
import csv
import json
import os
import random
from datetime import date, datetime, timezone
from pathlib import Path

HOME = Path(os.environ.get("FOODRUN_HOME", Path(__file__).resolve().parent.parent / "work" / "foodrun"))
LANDING = HOME / "landing"
NOTES = HOME / "lab_notes"
WAREHOUSE = HOME / "warehouse.duckdb"
CITIES = ["Pune", "Chennai", "Mumbai"]


def note(dag_id, msg):
    """Append a line to work/foodrun/lab_notes/<dag_id>.txt so lab scripts can show what tasks did."""
    NOTES.mkdir(parents=True, exist_ok=True)
    with open(NOTES / f"{dag_id}.txt", "a") as f:
        f.write(f"{datetime.now(timezone.utc):%H:%M:%S} {msg}\n")


def read_notes(dag_id):
    p = NOTES / f"{dag_id}.txt"
    return p.read_text().splitlines() if p.exists() else []


def clear_notes(dag_id):
    (NOTES / f"{dag_id}.txt").unlink(missing_ok=True)


def make_landing(day, cities=CITIES, n_per_city=200, seed=None):
    """Write landing/<day>/orders_<city>.csv like an upstream export would. Deterministic per day."""
    day = str(day)
    rng = random.Random(seed if seed is not None else int(day.replace("-", "")))
    d = LANDING / day
    d.mkdir(parents=True, exist_ok=True)
    paths = []
    for ci, city in enumerate(cities):
        p = d / f"orders_{city}.csv"
        with open(p, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["order_id", "order_date", "city", "restaurant_id", "amount"])
            for i in range(n_per_city):
                amt = round(rng.uniform(20, 1500), 2)
                w.writerow([f"{day.replace('-', '')}-{ci}-{i:04d}", day, city, rng.randint(1, 40), amt])
        paths.append(str(p))
    (d / "_SUCCESS").write_text(json.dumps({"files": len(paths)}))
    return paths


def read_csv(path):
    with open(path) as f:
        return [dict(r, restaurant_id=int(r["restaurant_id"]), amount=float(r["amount"])) for r in csv.DictReader(f)]


def validate(rows, min_amount):
    good = [r for r in rows if r["amount"] >= min_amount and r["order_id"]]
    return good, len(rows) - len(good)


def connect(retries=60):
    """DuckDB allows one writing process at a time; parallel Airflow tasks wait and retry for the file lock."""
    import time
    import duckdb
    HOME.mkdir(parents=True, exist_ok=True)
    for i in range(retries):
        try:
            con = duckdb.connect(str(WAREHOUSE))
            break
        except duckdb.IOException:
            if i == retries - 1:
                raise
            time.sleep(0.5)
    con.execute("""CREATE TABLE IF NOT EXISTS orders (order_id VARCHAR, order_date DATE, city VARCHAR,
                   restaurant_id INT, amount DOUBLE, loaded_at TIMESTAMP)""")
    con.execute("""CREATE TABLE IF NOT EXISTS daily_city_revenue (order_date DATE, city VARCHAR, orders BIGINT, revenue DOUBLE)""")
    return con


def load_append(rows):
    """NOT idempotent: every run adds rows again."""
    con = connect()
    con.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, now())",
                    [(r["order_id"], r["order_date"], r["city"], r["restaurant_id"], r["amount"]) for r in rows])
    con.close()


def load_partition(day, rows, city=None):
    """Idempotent: delete the day's (and city's) partition, then insert, in one transaction."""
    con = connect()
    con.execute("BEGIN")
    if city:
        con.execute("DELETE FROM orders WHERE order_date = ? AND city = ?", [str(day), city])
    else:
        con.execute("DELETE FROM orders WHERE order_date = ?", [str(day)])
    con.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, now())",
                    [(r["order_id"], r["order_date"], r["city"], r["restaurant_id"], r["amount"]) for r in rows])
    con.execute("COMMIT")
    con.close()


def build_daily_revenue(day):
    con = connect()
    con.execute("BEGIN")
    con.execute("DELETE FROM daily_city_revenue WHERE order_date = ?", [str(day)])
    con.execute("""INSERT INTO daily_city_revenue SELECT order_date, city, count(*), round(sum(amount), 2)
                   FROM orders WHERE order_date = ? GROUP BY ALL""", [str(day)])
    con.execute("COMMIT")
    out = con.execute("SELECT city, orders, revenue FROM daily_city_revenue WHERE order_date = ? ORDER BY city", [str(day)]).fetchall()
    con.close()
    return out


def query(sql, params=None):
    con = connect()
    out = con.execute(sql, params or []).fetchall()
    con.close()
    return out


def reset_warehouse():
    WAREHOUSE.unlink(missing_ok=True)
    Path(str(WAREHOUSE) + ".wal").unlink(missing_ok=True)
