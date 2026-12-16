"""21 product-analytics SQL problems on FoodRun data.

Each problem has: a prompt (what the interviewer says), the DuckDB SQL answer,
and an independent pandas reference. tests/test_analytics.py checks that both
give the same rows, so you can trust the SQL and also learn the pandas twin.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import pandas as pd

FUNNEL = ["app_open", "search", "view_restaurant", "add_to_cart", "checkout", "order_placed"]


@dataclass
class Problem:
    pid: str
    title: str
    prompt: str
    sql: str
    ref: Callable[[dict[str, pd.DataFrame]], pd.DataFrame]


def _day(s: pd.Series) -> pd.Series:
    return s.dt.normalize()


def _active(f) -> pd.DataFrame:
    e = f["events"]
    return pd.DataFrame({"user_id": e.user_id, "day": _day(e.event_time)}).drop_duplicates()


# ---------------------------------------------------------------- P01 DAU
def ref_p01(f):
    a = _active(f)
    return a.groupby("day").user_id.nunique().reset_index(name="dau")


# ---------------------------------------------------------------- P02 rolling 30-day MAU
def ref_p02(f):
    a = _active(f)
    rows = []
    for d in sorted(a.day.unique()):
        win = a[(a.day > d - pd.Timedelta(days=30)) & (a.day <= d)]
        rows.append({"day": d, "mau": win.user_id.nunique()})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- P03 stickiness
def ref_p03(f):
    m = ref_p01(f).merge(ref_p02(f), on="day")
    m["stickiness_pct"] = (100.0 * m.dau / m.mau).round(2)
    return m[["day", "dau", "mau", "stickiness_pct"]]


# ---------------------------------------------------------------- P04 new vs returning
def ref_p04(f):
    a = _active(f).merge(f["users"][["user_id", "signup_date"]], on="user_id")
    a["is_new"] = a.day == a.signup_date
    g = a.groupby("day").agg(new_users=("is_new", "sum"), active=("user_id", "nunique"))
    g["returning_users"] = g.active - g.new_users
    return g.reset_index()[["day", "new_users", "returning_users"]]


# ---------------------------------------------------------------- P05 D1 / D7 retention
def ref_p05(f):
    a = _active(f)
    u = f["users"][["user_id", "signup_date"]]
    last = a.day.max()
    u = u[u.signup_date + pd.Timedelta(days=7) <= last]
    act = set(zip(a.user_id, a.day))
    rows = []
    for sd, grp in u.groupby("signup_date"):
        ids = list(grp.user_id)
        d1 = sum((i, sd + pd.Timedelta(days=1)) in act for i in ids)
        d7 = sum((i, sd + pd.Timedelta(days=7)) in act for i in ids)
        rows.append({"signup_date": sd, "cohort_size": len(ids),
                     "d1_pct": round(100.0 * d1 / len(ids), 2),
                     "d7_pct": round(100.0 * d7 / len(ids), 2)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- P06 weekly cohort matrix
def ref_p06(f):
    a = _active(f).merge(f["users"][["user_id", "signup_date"]], on="user_id")
    a["cohort_week"] = a.signup_date - pd.to_timedelta(a.signup_date.dt.weekday, unit="D")
    a["act_week"] = a.day - pd.to_timedelta(a.day.dt.weekday, unit="D")
    a["week_number"] = (a.act_week - a.cohort_week).dt.days // 7
    size = a[a.week_number == 0].groupby("cohort_week").user_id.nunique()
    g = a.groupby(["cohort_week", "week_number"]).user_id.nunique().reset_index(name="active_users")
    g["retention_pct"] = (100.0 * g.active_users / g.cohort_week.map(size)).round(2)
    return g


# ---------------------------------------------------------------- P07 strict ordered funnel
def ref_p07(f):
    e = f["events"]
    first = e.pivot_table(index="session_id", columns="event", values="event_time", aggfunc="min")
    first = first.reindex(columns=FUNNEL)
    ok = first[FUNNEL[0]].notna()
    counts = [int(ok.sum())]
    for prev, cur in zip(FUNNEL, FUNNEL[1:]):
        ok = ok & first[cur].notna() & (first[prev] <= first[cur])
        counts.append(int(ok.sum()))
    rows = []
    for i, (step, n) in enumerate(zip(FUNNEL, counts), start=1):
        rows.append({"step_no": i, "step": step, "sessions": n,
                     "pct_of_top": round(100.0 * n / counts[0], 2),
                     "pct_of_prev": round(100.0 * n / counts[i - 2], 2) if i > 1 else 100.0})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- P08 conversion by platform
def ref_p08(f):
    e = f["events"]
    s = e.groupby(["platform", "session_id"]).event.apply(lambda x: "order_placed" in set(x))
    g = s.groupby("platform").agg(sessions="size", orders="sum").reset_index()
    g["conversion_pct"] = (100.0 * g.orders / g.sessions).round(2)
    return g


# ---------------------------------------------------------------- P09 median hours to first order
def ref_p09(f):
    o = f["orders"].groupby("user_id").order_time.min().reset_index()
    m = o.merge(f["users"], on="user_id")
    m["hours"] = (m.order_time - m.signup_date).dt.total_seconds() / 3600
    g = m.groupby("city").agg(users_with_order=("user_id", "count"),
                              median_hours_to_first_order=("hours", "median")).reset_index()
    g["median_hours_to_first_order"] = g.median_hours_to_first_order.round(2)
    return g


# ---------------------------------------------------------------- P10 3+ consecutive order days
def ref_p10(f):
    o = f["orders"]
    d = pd.DataFrame({"user_id": o.user_id, "day": _day(o.order_time)}).drop_duplicates()
    rows = []
    for uid, grp in d.sort_values("day").groupby("user_id"):
        days = list(grp.day)
        start = prev = days[0]
        n = 1
        for x in days[1:] + [None]:
            if x is not None and x - prev == pd.Timedelta(days=1):
                n += 1
            else:
                if n >= 3:
                    rows.append({"user_id": uid, "streak_start": start, "streak_days": n})
                if x is not None:
                    start, n = x, 1
            prev = x if x is not None else prev
    return pd.DataFrame(rows, columns=["user_id", "streak_start", "streak_days"])


# ---------------------------------------------------------------- P11 rolling 7-day revenue
def ref_p11(f):
    o = f["orders"]
    rev = o.groupby(_day(o.order_time)).amount.sum()
    idx = pd.date_range(rev.index.min(), rev.index.max(), freq="D")
    rev = rev.reindex(idx, fill_value=0.0)
    out = pd.DataFrame({"day": idx, "revenue": rev.values.round(2)})
    out["rolling_7d"] = rev.rolling(7, min_periods=1).sum().values.round(2)
    return out


# ---------------------------------------------------------------- P12 week-over-week growth
def ref_p12(f):
    o = f["orders"].copy()
    o["week"] = _day(o.order_time) - pd.to_timedelta(o.order_time.dt.weekday, unit="D")
    g = o.groupby("week").agg(orders=("order_id", "count"), revenue=("amount", "sum")).reset_index()
    g["revenue"] = g.revenue.round(2)
    prev = g.revenue.shift(1)
    g["wow_revenue_pct"] = (100.0 * (g.revenue - prev) / prev).round(2)
    return g


# ---------------------------------------------------------------- P13 top 3 restaurants per city
def ref_p13(f):
    o = f["orders"]
    g = o.groupby(["city", "restaurant_id"]).amount.sum().round(2).reset_index(name="revenue")
    g = g.sort_values(["city", "revenue", "restaurant_id"], ascending=[True, False, True])
    g["rnk"] = g.groupby("city").cumcount() + 1
    return g[g.rnk <= 3]


# ---------------------------------------------------------------- P14 repeat purchase rate
def ref_p14(f):
    o = f["orders"].sort_values(["user_id", "order_time", "order_id"])
    o["n"] = o.groupby("user_id").cumcount()
    first = o[o.n == 0].set_index("user_id").order_time
    second = o[o.n == 1].set_index("user_id").order_time
    u = f["users"].set_index("user_id")
    buyers = pd.DataFrame({"first": first})
    buyers["second"] = second
    buyers["repeat"] = (buyers.second - buyers["first"]) <= pd.Timedelta(days=30)
    buyers["signup_month"] = u.loc[buyers.index, "signup_date"].dt.to_period("M").dt.start_time
    g = buyers.groupby("signup_month").agg(buyers=("first", "size"),
                                           repeat_buyers=("repeat", "sum")).reset_index()
    g["repeat_rate_pct"] = (100.0 * g.repeat_buyers / g.buyers).round(2)
    return g


# ---------------------------------------------------------------- P15 user lifecycle per month
def ref_p15(f):
    a = _active(f)
    a["month"] = a.day.dt.to_period("M")
    by_m = a.groupby("month").user_id.apply(set).to_dict()
    signup = f["users"].assign(m=f["users"].signup_date.dt.to_period("M")).groupby("m").user_id.apply(set)
    months = sorted(by_m)
    rows = []
    for i, m in enumerate(months[1:], start=1):
        cur, prev = by_m[m], by_m[months[i - 1]]
        before = set().union(*[by_m[x] for x in months[:i - 1]]) if i > 1 else set()
        new = cur & signup.get(m, set())
        rows.append({"month": m.start_time, "active": len(cur), "new": len(new),
                     "retained": len(cur & prev),
                     "resurrected": len((cur - prev - new) & before),
                     "churned": len(prev - cur)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- P16 last-touch attribution
def ref_p16(f):
    e = f["events"]
    s = e.groupby("session_id").agg(user_id=("user_id", "first"), start=("event_time", "min"),
                                    channel=("channel", "first")).reset_index()
    o = f["orders"].sort_values("order_time")
    s = s.sort_values("start")
    m = pd.merge_asof(o, s, left_on="order_time", right_on="start", by="user_id",
                      direction="backward")
    g = m.groupby("channel").agg(orders=("order_id", "count"), revenue=("amount", "sum")).reset_index()
    g["revenue"] = g.revenue.round(2)
    return g


# ---------------------------------------------------------------- P17 A/B test conversion
def ref_p17(f):
    e = f["events"].merge(f["assignments"], on="user_id")
    s = e.groupby(["variant", "session_id"]).event.apply(set).reset_index()
    s["checkout"] = s.event.apply(lambda x: "checkout" in x)
    s["ordered"] = s.event.apply(lambda x: "order_placed" in x)
    g = s[s.checkout].groupby("variant").agg(checkout_sessions=("checkout", "size"),
                                             order_sessions=("ordered", "sum")).reset_index()
    g["conversion_pct"] = (100.0 * g.order_sessions / g.checkout_sessions).round(2)
    return g


def two_proportion_z(x1: int, n1: int, x2: int, n2: int) -> tuple[float, float]:
    """z score and two-sided p-value for p2 - p1 (pooled standard error)."""
    p1, p2 = x1 / n1, x2 / n2
    p = (x1 + x2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    z = (p2 - p1) / se
    pval = math.erfc(abs(z) / math.sqrt(2))
    return z, pval


# ---------------------------------------------------------------- P18 AOV by signup cohort
def ref_p18(f):
    o = f["orders"].merge(f["users"][["user_id", "signup_date"]], on="user_id")
    o["signup_month"] = o.signup_date.dt.to_period("M").dt.start_time
    g = o.groupby("signup_month").agg(orders=("order_id", "count"), aov=("amount", "mean")).reset_index()
    g["aov"] = g.aov.round(2)
    return g


# ---------------------------------------------------------------- P19 Pareto share
def ref_p19(f):
    r = f["orders"].groupby("user_id").amount.sum().reset_index()
    r = r.sort_values(["amount", "user_id"], ascending=[False, True])
    n = len(r)
    top = math.ceil(0.2 * n)
    share = 100.0 * r.amount.head(top).sum() / r.amount.sum()
    return pd.DataFrame([{"customers": n, "top_customers": top, "top_share_pct": round(share, 2)}])


# ---------------------------------------------------------------- P20 sessions per platform
def ref_p20(f):
    e = f["events"]
    s = e.groupby(["platform", "session_id"]).agg(user_id=("user_id", "first"),
                                                  t0=("event_time", "min"), t1=("event_time", "max"))
    s["minutes"] = (s.t1 - s.t0).dt.total_seconds() / 60
    s = s.reset_index()
    g = s.groupby("platform").agg(sessions=("session_id", "count"),
                                  avg_session_minutes=("minutes", "mean"),
                                  users=("user_id", "nunique")).reset_index()
    g["avg_session_minutes"] = g.avg_session_minutes.round(2)
    g["sessions_per_user"] = (g.sessions / g.users).round(2)
    return g[["platform", "sessions", "avg_session_minutes", "sessions_per_user"]]


# ---------------------------------------------------------------- P21 delivery percentiles
def ref_p21(f):
    o = f["orders"]
    g = o.groupby("city").delivery_minutes.agg(
        p50=lambda x: x.quantile(0.5), p90=lambda x: x.quantile(0.9)).reset_index()
    return g.round(2)


PROBLEMS: list[Problem] = [
    Problem("P01", "Daily active users", "Count distinct active users per day.", """
SELECT CAST(event_time AS DATE) AS day, COUNT(DISTINCT user_id) AS dau
FROM events GROUP BY 1""", ref_p01),
    Problem("P02", "Rolling 30-day MAU", "For every day, count distinct users active in the 30 days ending that day.", """
WITH act AS (SELECT DISTINCT user_id, CAST(event_time AS DATE) AS d FROM events),
     days AS (SELECT DISTINCT d FROM act)
SELECT days.d AS day, COUNT(DISTINCT act.user_id) AS mau
FROM days JOIN act ON act.d > days.d - INTERVAL 30 DAY AND act.d <= days.d
GROUP BY 1""", ref_p02),
    Problem("P03", "Stickiness (DAU/MAU)", "Show DAU, rolling MAU and DAU/MAU % per day.", """
WITH act AS (SELECT DISTINCT user_id, CAST(event_time AS DATE) AS d FROM events),
     dau AS (SELECT d, COUNT(*) AS dau FROM act GROUP BY d),
     mau AS (SELECT dau.d, COUNT(DISTINCT act.user_id) AS mau
             FROM dau JOIN act ON act.d > dau.d - INTERVAL 30 DAY AND act.d <= dau.d GROUP BY dau.d)
SELECT dau.d AS day, dau, mau, ROUND(100.0 * dau / mau, 2) AS stickiness_pct
FROM dau JOIN mau USING (d)""", ref_p03),
    Problem("P04", "New vs returning users", "Per day, split active users into new (signed up that day) and returning.", """
WITH act AS (SELECT DISTINCT user_id, CAST(event_time AS DATE) AS d FROM events)
SELECT a.d AS day,
       COUNT(*) FILTER (WHERE a.d = u.signup_date)  AS new_users,
       COUNT(*) FILTER (WHERE a.d <> u.signup_date) AS returning_users
FROM act a JOIN users u USING (user_id) GROUP BY 1""", ref_p04),
    Problem("P05", "D1 and D7 retention by signup day", "For each signup-day cohort with 7 days of data, what % came back on day 1 and day 7?", """
WITH act AS (SELECT DISTINCT user_id, CAST(event_time AS DATE) AS d FROM events),
     last AS (SELECT MAX(d) AS last_day FROM act)
SELECT u.signup_date, COUNT(*) AS cohort_size,
       ROUND(100.0 * COUNT(a1.user_id) / COUNT(*), 2) AS d1_pct,
       ROUND(100.0 * COUNT(a7.user_id) / COUNT(*), 2) AS d7_pct
FROM users u CROSS JOIN last
LEFT JOIN act a1 ON a1.user_id = u.user_id AND a1.d = u.signup_date + 1
LEFT JOIN act a7 ON a7.user_id = u.user_id AND a7.d = u.signup_date + 7
WHERE u.signup_date + 7 <= last.last_day
GROUP BY 1""", ref_p05),
    Problem("P06", "Weekly cohort retention matrix", "Rows = signup week, columns = weeks since signup, values = % of the cohort active.", """
WITH act AS (SELECT DISTINCT user_id, CAST(event_time AS DATE) AS d FROM events),
     x AS (SELECT u.user_id, CAST(date_trunc('week', u.signup_date) AS DATE) AS cohort_week,
                  CAST(date_trunc('week', a.d) AS DATE) AS act_week
           FROM act a JOIN users u USING (user_id)),
     y AS (SELECT cohort_week, datediff('day', cohort_week, act_week) // 7 AS week_number,
                  COUNT(DISTINCT user_id) AS active_users FROM x GROUP BY 1, 2)
SELECT cohort_week, week_number, active_users,
       ROUND(100.0 * active_users / FIRST_VALUE(active_users) OVER (
             PARTITION BY cohort_week ORDER BY week_number), 2) AS retention_pct
FROM y""", ref_p06),
    Problem("P07", "Strict ordered funnel", "Sessions reaching each step, counting a step only if every earlier step happened before it in the same session.", """
WITH s AS (
  SELECT session_id,
    MIN(event_time) FILTER (WHERE event = 'app_open')        AS t1,
    MIN(event_time) FILTER (WHERE event = 'search')          AS t2,
    MIN(event_time) FILTER (WHERE event = 'view_restaurant') AS t3,
    MIN(event_time) FILTER (WHERE event = 'add_to_cart')     AS t4,
    MIN(event_time) FILTER (WHERE event = 'checkout')        AS t5,
    MIN(event_time) FILTER (WHERE event = 'order_placed')    AS t6
  FROM events GROUP BY session_id),
c AS (
  SELECT 1 AS step_no, 'app_open' AS step, COUNT(t1) AS sessions FROM s UNION ALL
  SELECT 2, 'search', COUNT(*) FILTER (WHERE t1 <= t2) FROM s UNION ALL
  SELECT 3, 'view_restaurant', COUNT(*) FILTER (WHERE t1 <= t2 AND t2 <= t3) FROM s UNION ALL
  SELECT 4, 'add_to_cart', COUNT(*) FILTER (WHERE t1 <= t2 AND t2 <= t3 AND t3 <= t4) FROM s UNION ALL
  SELECT 5, 'checkout', COUNT(*) FILTER (WHERE t1 <= t2 AND t2 <= t3 AND t3 <= t4 AND t4 <= t5) FROM s UNION ALL
  SELECT 6, 'order_placed', COUNT(*) FILTER (WHERE t1 <= t2 AND t2 <= t3 AND t3 <= t4 AND t4 <= t5 AND t5 <= t6) FROM s)
SELECT step_no, step, sessions,
       ROUND(100.0 * sessions / FIRST_VALUE(sessions) OVER (ORDER BY step_no), 2) AS pct_of_top,
       COALESCE(ROUND(100.0 * sessions / LAG(sessions) OVER (ORDER BY step_no), 2), 100.0) AS pct_of_prev
FROM c""", ref_p07),
    Problem("P08", "Conversion by platform", "Session-to-order conversion % for android, ios and web.", """
WITH s AS (SELECT platform, session_id, BOOL_OR(event = 'order_placed') AS ordered
           FROM events GROUP BY 1, 2)
SELECT platform, COUNT(*) AS sessions, COUNT(*) FILTER (WHERE ordered) AS orders,
       ROUND(100.0 * COUNT(*) FILTER (WHERE ordered) / COUNT(*), 2) AS conversion_pct
FROM s GROUP BY 1""", ref_p08),
    Problem("P09", "Median time to first order", "Per city, median hours from signup (midnight) to a user's first order.", """
WITH f AS (SELECT user_id, MIN(order_time) AS first_order FROM orders GROUP BY 1)
SELECT u.city, COUNT(*) AS users_with_order,
       ROUND(MEDIAN(epoch(f.first_order - CAST(u.signup_date AS TIMESTAMP)) / 3600.0), 2)
         AS median_hours_to_first_order
FROM f JOIN users u USING (user_id) GROUP BY 1""", ref_p09),
    Problem("P10", "Ordered 3+ days in a row", "Find every streak of 3 or more consecutive order days per user (gaps and islands).", """
WITH d AS (SELECT DISTINCT user_id, CAST(order_time AS DATE) AS day FROM orders),
     g AS (SELECT user_id, day,
                  day - CAST(ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY day) AS INTEGER) AS grp
           FROM d)
SELECT user_id, MIN(day) AS streak_start, COUNT(*) AS streak_days
FROM g GROUP BY user_id, grp HAVING COUNT(*) >= 3""", ref_p10),
    Problem("P11", "Rolling 7-day revenue", "Daily revenue and the rolling 7-day sum, with zero-revenue days filled in.", """
WITH r AS (SELECT CAST(order_time AS DATE) AS day, SUM(amount) AS revenue FROM orders GROUP BY 1),
     cal AS (SELECT CAST(range AS DATE) AS day
             FROM range((SELECT MIN(day) FROM r), (SELECT MAX(day) FROM r) + INTERVAL 1 DAY, INTERVAL 1 DAY))
SELECT cal.day, ROUND(COALESCE(r.revenue, 0), 2) AS revenue,
       ROUND(SUM(COALESCE(r.revenue, 0)) OVER (ORDER BY cal.day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2)
         AS rolling_7d
FROM cal LEFT JOIN r USING (day)""", ref_p11),
    Problem("P12", "Week-over-week growth", "Orders and revenue per ISO week, and revenue growth % vs the previous week.", """
WITH w AS (SELECT CAST(date_trunc('week', order_time) AS DATE) AS week, COUNT(*) AS orders,
                  ROUND(SUM(amount), 2) AS revenue FROM orders GROUP BY 1)
SELECT week, orders, revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY week)) / LAG(revenue) OVER (ORDER BY week), 2)
         AS wow_revenue_pct
FROM w""", ref_p12),
    Problem("P13", "Top 3 restaurants per city", "Top 3 restaurants by revenue in each city; break ties by lower restaurant_id.", """
SELECT city, restaurant_id, revenue, rnk FROM (
  SELECT city, restaurant_id, ROUND(SUM(amount), 2) AS revenue,
         ROW_NUMBER() OVER (PARTITION BY city ORDER BY SUM(amount) DESC, restaurant_id) AS rnk
  FROM orders GROUP BY 1, 2)
WHERE rnk <= 3""", ref_p13),
    Problem("P14", "Repeat purchase rate", "By signup month: buyers, and % whose second order came within 30 days of the first.", """
WITH o AS (SELECT user_id, order_time,
                  ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY order_time, order_id) AS n FROM orders),
     b AS (SELECT user_id, MAX(order_time) FILTER (WHERE n = 1) AS first_o,
                  MAX(order_time) FILTER (WHERE n = 2) AS second_o FROM o GROUP BY 1)
SELECT CAST(date_trunc('month', u.signup_date) AS DATE) AS signup_month, COUNT(*) AS buyers,
       COUNT(*) FILTER (WHERE second_o - first_o <= INTERVAL 30 DAY) AS repeat_buyers,
       ROUND(100.0 * COUNT(*) FILTER (WHERE second_o - first_o <= INTERVAL 30 DAY) / COUNT(*), 2)
         AS repeat_rate_pct
FROM b JOIN users u USING (user_id) GROUP BY 1""", ref_p14),
    Problem("P15", "User lifecycle per month", "Per month: active, new, retained (also active last month), resurrected (back after a gap) and churned (active last month, not this one).", """
WITH a AS (SELECT DISTINCT user_id, CAST(date_trunc('month', event_time) AS DATE) AS m FROM events),
     months AS (SELECT DISTINCT m FROM a),
     pairs AS (SELECT m, LAG(m) OVER (ORDER BY m) AS pm FROM months),
     cur AS (SELECT p.m, p.pm, a.user_id FROM pairs p JOIN a ON a.m = p.m WHERE p.pm IS NOT NULL),
     prev AS (SELECT p.m, a.user_id FROM pairs p JOIN a ON a.m = p.pm),
     flags AS (
       SELECT c.m, c.user_id,
              EXISTS (SELECT 1 FROM prev WHERE prev.m = c.m AND prev.user_id = c.user_id) AS was_prev,
              CAST(date_trunc('month', u.signup_date) AS DATE) = c.m AS is_new,
              EXISTS (SELECT 1 FROM a b WHERE b.user_id = c.user_id AND b.m < c.pm) AS seen_before
       FROM cur c JOIN users u USING (user_id))
SELECT f.m AS month, COUNT(*) AS active,
       COUNT(*) FILTER (WHERE is_new) AS new,
       COUNT(*) FILTER (WHERE was_prev) AS retained,
       COUNT(*) FILTER (WHERE NOT was_prev AND NOT is_new AND seen_before) AS resurrected,
       (SELECT COUNT(*) FROM prev p WHERE p.m = f.m
          AND NOT EXISTS (SELECT 1 FROM cur c WHERE c.m = p.m AND c.user_id = p.user_id)) AS churned
FROM flags f GROUP BY f.m""", ref_p15),
    Problem("P16", "Last-touch channel attribution", "Credit each order to the channel of the user's latest session that started at or before the order (ASOF join).", """
WITH s AS (SELECT session_id, ANY_VALUE(user_id) AS user_id, MIN(event_time) AS start,
                  ANY_VALUE(channel) AS channel FROM events GROUP BY 1)
SELECT s.channel, COUNT(*) AS orders, ROUND(SUM(o.amount), 2) AS revenue
FROM orders o ASOF JOIN s ON o.user_id = s.user_id AND o.order_time >= s.start
GROUP BY 1""", ref_p16),
    Problem("P17", "A/B test: checkout to order", "For experiment one_tap_checkout: sessions that reached checkout, how many ordered, and conversion % per variant.", """
WITH s AS (SELECT a.variant, e.session_id,
                  BOOL_OR(e.event = 'checkout') AS checkout, BOOL_OR(e.event = 'order_placed') AS ordered
           FROM events e JOIN assignments a USING (user_id) GROUP BY 1, 2)
SELECT variant, COUNT(*) AS checkout_sessions, COUNT(*) FILTER (WHERE ordered) AS order_sessions,
       ROUND(100.0 * COUNT(*) FILTER (WHERE ordered) / COUNT(*), 2) AS conversion_pct
FROM s WHERE checkout GROUP BY 1""", ref_p17),
    Problem("P18", "Average order value by signup cohort", "Orders and average order value per signup month.", """
SELECT CAST(date_trunc('month', u.signup_date) AS DATE) AS signup_month, COUNT(*) AS orders,
       ROUND(AVG(o.amount), 2) AS aov
FROM orders o JOIN users u USING (user_id) GROUP BY 1""", ref_p18),
    Problem("P19", "Pareto: top 20% customers' revenue share", "What % of revenue comes from the top 20% of customers (ceil), ranked by revenue then user_id?", """
WITH r AS (SELECT user_id, SUM(amount) AS rev FROM orders GROUP BY 1),
     k AS (SELECT *, ROW_NUMBER() OVER (ORDER BY rev DESC, user_id) AS rn,
                  COUNT(*) OVER () AS n FROM r)
SELECT MAX(n) AS customers, CAST(CEIL(0.2 * MAX(n)) AS BIGINT) AS top_customers,
       ROUND(100.0 * SUM(rev) FILTER (WHERE rn <= CEIL(0.2 * n)) / SUM(rev), 2) AS top_share_pct
FROM k""", ref_p19),
    Problem("P20", "Sessions per platform", "Per platform: sessions, average session length (minutes) and sessions per user.", """
WITH s AS (SELECT platform, session_id, ANY_VALUE(user_id) AS user_id,
                  epoch(MAX(event_time) - MIN(event_time)) / 60.0 AS minutes
           FROM events GROUP BY 1, 2)
SELECT platform, COUNT(*) AS sessions, ROUND(AVG(minutes), 2) AS avg_session_minutes,
       ROUND(COUNT(*) / COUNT(DISTINCT user_id), 2) AS sessions_per_user
FROM s GROUP BY 1""", ref_p20),
    Problem("P21", "Delivery time percentiles", "Median (p50) and p90 delivery minutes per city.", """
SELECT city, ROUND(quantile_cont(delivery_minutes, 0.5), 2) AS p50,
       ROUND(quantile_cont(delivery_minutes, 0.9), 2) AS p90
FROM orders GROUP BY 1""", ref_p21),
]
