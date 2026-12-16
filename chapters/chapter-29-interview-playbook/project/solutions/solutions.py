"""Code-checked solutions for exercises 1-10 (see ../../16-exercises.md).

SQL answers run on DuckDB and are checked against a pandas version.
PySpark answers (9, 10) are checked against the same DuckDB data.
Run: python solutions/solutions.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "analytics"), str(ROOT / "pyspark_live")]

import pandas as pd  # noqa: E402

from common import DATA, connect, frames, same  # noqa: E402

SQL = {
    1: ("Weekly active users per ISO week", """
SELECT CAST(date_trunc('week', event_time) AS DATE) AS week, COUNT(DISTINCT user_id) AS wau
FROM events GROUP BY 1"""),
    2: ("% of users who ordered within 7 days of signup, by city", """
SELECT u.city, COUNT(*) AS users,
       ROUND(100.0 * COUNT(*) FILTER (WHERE f.first_order < CAST(u.signup_date AS TIMESTAMP) + INTERVAL 7 DAY) / COUNT(*), 2)
         AS ordered_7d_pct
FROM users u LEFT JOIN (SELECT user_id, MIN(order_time) AS first_order FROM orders GROUP BY 1) f USING (user_id)
GROUP BY 1"""),
    3: ("Sessions with add_to_cart but no view_restaurant before it", """
WITH s AS (SELECT session_id,
                  MIN(event_time) FILTER (WHERE event = 'view_restaurant') AS v,
                  MIN(event_time) FILTER (WHERE event = 'add_to_cart') AS c
           FROM events GROUP BY 1)
SELECT COUNT(*) AS broken_sessions FROM s WHERE c IS NOT NULL AND (v IS NULL OR v > c)"""),
    4: ("Users whose first order was on their signup day, by platform", """
WITH f AS (SELECT user_id, MIN(order_time) AS first_order FROM orders GROUP BY 1)
SELECT u.platform, COUNT(*) AS same_day_buyers
FROM f JOIN users u USING (user_id)
WHERE CAST(f.first_order AS DATE) = u.signup_date GROUP BY 1"""),
    5: ("Longest order-day streak per user (users with a streak of 2+)", """
WITH d AS (SELECT DISTINCT user_id, CAST(order_time AS DATE) AS day FROM orders),
     g AS (SELECT user_id, day - CAST(ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY day) AS INTEGER) AS grp FROM d),
     s AS (SELECT user_id, COUNT(*) AS n FROM g GROUP BY user_id, grp)
SELECT user_id, MAX(n) AS longest_streak FROM s GROUP BY 1 HAVING MAX(n) >= 2"""),
    6: ("Restaurants whose November revenue (1-14) beat October (1-14) by more than 10%", """
WITH r AS (SELECT restaurant_id,
                  SUM(amount) FILTER (WHERE order_time >= '2026-10-01' AND order_time < '2026-10-15') AS oct,
                  SUM(amount) FILTER (WHERE order_time >= '2026-11-01' AND order_time < '2026-11-15') AS nov
           FROM orders GROUP BY 1)
SELECT restaurant_id, ROUND(oct, 2) AS oct, ROUND(nov, 2) AS nov,
       ROUND(100.0 * (nov - oct) / oct, 2) AS growth_pct
FROM r WHERE nov > oct * 1.10"""),
    7: ("Median days between first and second order, by platform", """
WITH o AS (SELECT user_id, order_time,
                  ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY order_time, order_id) AS n FROM orders),
     g AS (SELECT user_id, epoch(MAX(order_time) FILTER (WHERE n = 2) - MAX(order_time) FILTER (WHERE n = 1)) / 86400.0 AS gap
           FROM o GROUP BY 1)
SELECT u.platform, COUNT(*) AS repeaters, ROUND(MEDIAN(gap), 2) AS median_days
FROM g JOIN users u USING (user_id) WHERE gap IS NOT NULL GROUP BY 1"""),
    8: ("Peak order hour per city (ties -> earlier hour)", """
SELECT city, hr AS peak_hour, orders FROM (
  SELECT city, hour(order_time) AS hr, COUNT(*) AS orders,
         ROW_NUMBER() OVER (PARTITION BY city ORDER BY COUNT(*) DESC, hour(order_time)) AS rn
  FROM orders GROUP BY 1, 2) WHERE rn = 1"""),
}


def pandas_answers(f: dict[str, pd.DataFrame]) -> dict[int, pd.DataFrame]:
    e, u, o = f["events"], f["users"], f["orders"]
    out: dict[int, pd.DataFrame] = {}
    wk = e.event_time.dt.normalize() - pd.to_timedelta(e.event_time.dt.weekday, unit="D")
    out[1] = e.assign(week=wk).groupby("week").user_id.nunique().reset_index(name="wau")

    first = o.groupby("user_id").order_time.min()
    m = u.set_index("user_id").join(first.rename("first_order"))
    m["ok"] = m.first_order < m.signup_date + pd.Timedelta(days=7)
    g = m.groupby("city").agg(users=("ok", "size"), k=("ok", "sum")).reset_index()
    g["ordered_7d_pct"] = (100.0 * g.k / g.users).round(2)
    out[2] = g[["city", "users", "ordered_7d_pct"]]

    p = e.pivot_table(index="session_id", columns="event", values="event_time", aggfunc="min")
    broken = p[p.add_to_cart.notna() & (p.view_restaurant.isna() | (p.view_restaurant > p.add_to_cart))]
    out[3] = pd.DataFrame({"broken_sessions": [len(broken)]})

    fm = u.set_index("user_id").join(first.rename("first_order"), how="inner")
    fm = fm[fm.first_order.dt.normalize() == fm.signup_date]
    out[4] = fm.groupby("platform").size().reset_index(name="same_day_buyers")

    d = pd.DataFrame({"user_id": o.user_id, "day": o.order_time.dt.normalize()}).drop_duplicates()
    rows = []
    for uid, grp in d.sort_values("day").groupby("user_id"):
        best = cur = 1
        days = list(grp.day)
        for a, b in zip(days, days[1:]):
            cur = cur + 1 if b - a == pd.Timedelta(days=1) else 1
            best = max(best, cur)
        if best >= 2:
            rows.append({"user_id": uid, "longest_streak": best})
    out[5] = pd.DataFrame(rows)

    oct_ = o[(o.order_time >= "2026-10-01") & (o.order_time < "2026-10-15")].groupby("restaurant_id").amount.sum()
    nov = o[(o.order_time >= "2026-11-01") & (o.order_time < "2026-11-15")].groupby("restaurant_id").amount.sum()
    r = pd.DataFrame({"oct": oct_, "nov": nov}).dropna()
    r = r[r.nov > r.oct * 1.10]
    r["growth_pct"] = (100.0 * (r.nov - r.oct) / r.oct).round(2)
    out[6] = r.round(2).reset_index()

    s = o.sort_values(["user_id", "order_time", "order_id"]).copy()
    s["n"] = s.groupby("user_id").cumcount()
    gap = (s[s.n == 1].set_index("user_id").order_time - s[s.n == 0].set_index("user_id").order_time).dropna()
    gg = pd.DataFrame({"gap": gap.dt.total_seconds() / 86400}).join(u.set_index("user_id").platform)
    out[7] = (gg.groupby("platform").gap.agg(repeaters="size", median_days="median").round(2).reset_index())

    h = o.assign(hr=o.order_time.dt.hour).groupby(["city", "hr"]).size().reset_index(name="orders")
    h = h.sort_values(["city", "orders", "hr"], ascending=[True, False, True]).groupby("city").head(1)
    out[8] = h.rename(columns={"hr": "peak_hour"})
    return out


def pyspark_answers(con) -> list[tuple[str, bool]]:
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    from live_coding import spark_session

    spark = spark_session()
    orders = spark.read.csv(str(DATA / "orders.csv"), header=True, inferSchema=True)
    users = spark.read.csv(str(DATA / "users.csv"), header=True, inferSchema=True)
    results = []

    # 9. Top 2 restaurants per city by order count (ties -> lower restaurant_id)
    w = Window.partitionBy("city").orderBy(F.col("n").desc(), "restaurant_id")
    top2 = (orders.groupBy("city", "restaurant_id").agg(F.count("*").alias("n"))
                  .withColumn("rn", F.row_number().over(w)).filter("rn <= 2")
                  .select("city", "restaurant_id", "n").toPandas())
    ref9 = con.execute("""SELECT city, restaurant_id, n FROM (SELECT city, restaurant_id, COUNT(*) AS n,
        ROW_NUMBER() OVER (PARTITION BY city ORDER BY COUNT(*) DESC, restaurant_id) AS rn
        FROM orders GROUP BY 1, 2) WHERE rn <= 2""").df()
    results.append(("9  PySpark top 2 restaurants per city", same(top2, ref9)))

    # 10. Users who never ordered (left anti join), count per platform
    never = (users.join(orders.select("user_id").distinct(), "user_id", "left_anti")
                  .groupBy("platform").count().withColumnRenamed("count", "never_ordered").toPandas())
    ref10 = con.execute("""SELECT platform, COUNT(*) AS never_ordered FROM users
        WHERE user_id NOT IN (SELECT user_id FROM orders) GROUP BY 1""").df()
    results.append(("10 PySpark users who never ordered", same(never, ref10)))
    spark.stop()
    return results


def main(with_spark: bool = True) -> bool:
    con = connect()
    ref = pandas_answers(frames())
    ok_all = True
    for n, (title, sql) in SQL.items():
        got = con.execute(sql).df()
        ok = same(got, ref[n])
        ok_all &= ok
        print(f"{'✓' if ok else '✗'} {n:<2} {title}")
        print("   " + got.sort_values(list(got.columns)).head(4).to_string(index=False).replace("\n", "\n   "))
    if with_spark:
        for title, ok in pyspark_answers(con):
            ok_all &= ok
            print(f"{'✓' if ok else '✗'} {title}")
    print("ALL CORRECT" if ok_all else "SOME WRONG")
    return ok_all


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
