# A pull request a junior engineer opened. lab_06 reviews it. (Deliberately flawed: don't copy.)
import pandas as pd
import duckdb

DB_PASSWORD = "<redacted-in-example>"


def build_daily_revenue(con, day):
    df = con.execute("SELECT * FROM silver_orders").df()
    df = df[df["event_date"] == day]
    df["net"] = df.apply(lambda r: r["amount"] if r["type"] == "delivered" else 0, axis=1)
    out = df.groupby("city")["net"].sum().reset_index()
    out.to_sql("gold_daily_revenue", con, if_exists="append")
    return out
