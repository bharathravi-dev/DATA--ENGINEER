"""AI-assisted round practice: six plausible-looking answers an assistant might give.

Every one runs without error and every one is wrong. Find the bug by reading,
then run this script to see how far off each is from the verified answer.

    python analytics/ai_review.py           # all six, with the size of the error
    python analytics/ai_review.py A3        # one
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import connect, frames, same  # noqa: E402
from problems import PROBLEMS  # noqa: E402

BY_ID = {p.pid: p for p in PROBLEMS}

FLAWED = {
    "A1": ("P02", "MAU as a sum of DAU", """
WITH dau AS (SELECT CAST(event_time AS DATE) AS d, COUNT(DISTINCT user_id) AS n FROM events GROUP BY 1)
SELECT d AS day, SUM(n) OVER (ORDER BY d ROWS BETWEEN 29 PRECEDING AND CURRENT ROW) AS mau FROM dau"""),
    "A2": ("P05", "Retention with an INNER JOIN", """
WITH act AS (SELECT DISTINCT user_id, CAST(event_time AS DATE) AS d FROM events)
SELECT u.signup_date, COUNT(DISTINCT u.user_id) AS cohort_size,
       ROUND(100.0 * COUNT(DISTINCT a.user_id) FILTER (WHERE a.d = u.signup_date + 1) / COUNT(DISTINCT u.user_id), 2) AS d1_pct,
       ROUND(100.0 * COUNT(DISTINCT a.user_id) FILTER (WHERE a.d = u.signup_date + 7) / COUNT(DISTINCT u.user_id), 2) AS d7_pct
FROM users u JOIN act a ON a.user_id = u.user_id AND a.d IN (u.signup_date + 1, u.signup_date + 7)
WHERE u.signup_date + 7 <= (SELECT MAX(d) FROM act)
GROUP BY 1"""),
    "A3": ("P10", "Streaks with RANK over all users", """
WITH d AS (SELECT DISTINCT user_id, CAST(order_time AS DATE) AS day FROM orders),
     g AS (SELECT user_id, day, day - CAST(RANK() OVER (ORDER BY day) AS INTEGER) AS grp FROM d)
SELECT user_id, MIN(day) AS streak_start, COUNT(*) AS streak_days
FROM g GROUP BY user_id, grp HAVING COUNT(*) >= 3"""),
    "A4": ("P11", "Rolling 7 days without a calendar", """
WITH r AS (SELECT CAST(order_time AS DATE) AS day, SUM(amount) AS revenue FROM orders GROUP BY 1)
SELECT day, ROUND(revenue, 2) AS revenue,
       ROUND(SUM(revenue) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2) AS rolling_7d
FROM r"""),
    "A5": ("P13", "Top 3 with RANK and no tie-break", """
SELECT city, restaurant_id, revenue, rnk FROM (
  SELECT city, restaurant_id, ROUND(SUM(amount), 2) AS revenue,
         RANK() OVER (PARTITION BY city ORDER BY ROUND(SUM(amount), -3) DESC) AS rnk
  FROM orders GROUP BY 1, 2) WHERE rnk <= 3"""),
    "A6": ("P17", "A/B conversion over all sessions", """
WITH s AS (SELECT a.variant, e.session_id,
                  BOOL_OR(e.event = 'checkout') AS checkout, BOOL_OR(e.event = 'order_placed') AS ordered
           FROM events e JOIN assignments a USING (user_id) GROUP BY 1, 2)
SELECT variant, COUNT(*) FILTER (WHERE checkout) AS checkout_sessions,
       COUNT(*) FILTER (WHERE ordered) AS order_sessions,
       ROUND(100.0 * COUNT(*) FILTER (WHERE ordered) / COUNT(*), 2) AS conversion_pct
FROM s GROUP BY 1"""),
}

BUGS = {
    "A1": "Distinct users can't be summed: a user active on 10 days is counted 10 times. Also ROWS counts rows, not days.",
    "A2": "The INNER JOIN keeps only users active on day 1 or 7, but the cohort size counts only them too, so retention is wildly inflated.",
    "A3": "RANK() has no PARTITION BY user_id, so the row number is shared across all users and the groups mean nothing.",
    "A4": "No calendar spine: ROWS BETWEEN 6 PRECEDING spans more than 7 days when a day has no orders. It looks right on the full data (orders every day) and breaks for one restaurant, which is exactly how it would pass a quick check and fail in production.",
    "A5": "It ranks on revenue rounded to the nearest thousand, so close restaurants tie and the order is wrong. RANK also has no tie-break, so the result can change between runs or return more than 3 rows.",
    "A6": "The denominator is all sessions, not sessions that reached checkout. The metric answers a different question.",
}


SPARSE = {"A4"}   # bugs that only show when some days have no data


def check(key: str, con, f) -> tuple[bool, str]:
    pid, title, sql = FLAWED[key]
    if key in SPARSE:
        # FoodRun as a whole has orders every day, which hides the bug. One restaurant doesn't.
        con = connect()
        con.execute("CREATE OR REPLACE TABLE orders AS SELECT * FROM orders WHERE restaurant_id = 1")
        f = dict(f, orders=f["orders"][f["orders"].restaurant_id == 1])
    got = con.execute(sql).df()
    want = BY_ID[pid].ref(f)
    try:
        ok = same(got, want)
    except AssertionError as e:
        return False, str(e)
    return ok, f"{len(got)} rows vs {len(want)} expected"


def main(argv: list[str]) -> None:
    con, f = connect(), frames()
    for key in (argv or list(FLAWED)):
        pid, title, sql = FLAWED[key]
        ok, detail = check(key, con, f)
        print(f"{key} ({pid}) {title}: {'CORRECT?!' if ok else 'WRONG'} ({detail})")
        print(f"    bug: {BUGS[key]}")


if __name__ == "__main__":
    main(sys.argv[1:])
