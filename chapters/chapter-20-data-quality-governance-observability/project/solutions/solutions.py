"""Checks for Chapter 20 exercises 5, 11, 14, 18 and 20. Run from project/: python solutions/solutions.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import monitors  # noqa: E402
from common import con  # noqa: E402
from quality import ORDER_RULES, Rule, apply_rules  # noqa: E402

c = con()


def ex05_orphan_rule():
    """Exercise 5: add 'customer_exists' as warn, then as drop, on 2026-03-02."""
    rule = "customer_id IN (SELECT customer_id FROM customers)"
    src = "SELECT * EXCLUDE (order_date) FROM orders WHERE order_date = '2026-03-02'"
    _, _, warn = apply_rules(c, src, ORDER_RULES + [Rule("customer_exists", rule, "warn")])
    _, _, drop = apply_rules(c, src, ORDER_RULES + [Rule("customer_exists", rule, "drop")])
    n = warn["violations"]["customer_exists"]["rows"]
    print(f"ex05 orphans on 2026-03-02: {n}; valid rows warn={warn['rows_valid']} drop={drop['rows_valid']}")
    assert warn["rows_valid"] - drop["rows_valid"] <= n and n > 0


def ex11_impact_of_amount():
    """Exercise 11: everything downstream of raw_orders.amount."""
    cat = catalog.build({})
    affected = sorted(catalog.downstream(cat, "raw_orders.amount"))
    print("ex11 downstream of raw_orders.amount:", affected)
    assert affected == ["mart_city_revenue.revenue", "mart_customer_value.lifetime_value", "stg_orders.amount"]


def ex14_k_anonymity():
    """Exercise 14: smallest group size for quasi-identifiers (city, signup year) vs (city, signup date)."""
    for qi in ["city, year(signup_date)", "city, signup_date"]:
        k, groups_lt5 = c.sql(f"""SELECT min(n), sum((n < 5)::INT) FROM (SELECT {qi}, count(*) n FROM customers GROUP BY ALL)""").fetchone()
        print(f"ex14 quasi-identifiers ({qi}): k = {k}, groups smaller than 5: {groups_lt5}")
    k_year = c.sql("SELECT min(n) FROM (SELECT city, year(signup_date), count(*) n FROM customers GROUP BY ALL)").fetchone()[0]
    assert k_year >= 5


def ex18_threshold_sweep():
    """Exercise 18: same-weekday volume monitor, thresholds 0.10 / 0.20 / 0.35 over the last 21 days."""
    rows = c.execute("SELECT order_date::VARCHAR, rows FROM arrivals ORDER BY 1").fetchall()
    days, cnt = [d for d, _ in rows], dict(rows)
    for thr in (0.10, 0.20, 0.35):
        flagged = []
        for i in range(len(days) - 21, len(days)):
            same = [cnt[days[j]] for j in range(i - 7, -1, -7)][:4]
            if monitors.volume_anomaly([], cnt[days[i]], same, threshold=thr)[0]:
                flagged.append(days[i][5:])
        print(f"ex18 threshold {thr:.2f}: {len(flagged)} alerts {flagged}")
        if thr == 0.35:
            assert flagged == ["03-06"]


def ex20_error_budget():
    """Exercise 20: 99% freshness over 30 days = 0.3 bad days of budget; one late day = 333% used."""
    s = monitors.slo_report([True] * 29 + [False], 0.99)
    print(f"ex20 target 99%: budget {s['budget_events']} days, one late day uses {s['budget_used_pct']}%")
    assert s["budget_events"] == 0.3


if __name__ == "__main__":
    ex05_orphan_rule()
    ex11_impact_of_amount()
    ex14_k_anonymity()
    ex18_threshold_sweep()
    ex20_error_budget()
    print("all solution checks passed")
