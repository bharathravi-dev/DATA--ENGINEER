from decimal import Decimal

from foodrun_etl.cli import main
from foodrun_etl.transform import daily_city_revenue, parse_orders

CSV = """order_id,city,amount,status,ordered_at
1,pune,100.50,delivered,2026-03-01T10:00:00
2,Pune,49.50,DELIVERED,2026-03-01T11:00:00
3,Chennai,80,cancelled,2026-03-01T12:00:00
4,Chennai,-5,delivered,2026-03-01T12:30:00
5,Delhi,abc,delivered,2026-03-01T13:00:00
6,Delhi,70,lost,2026-03-01T13:30:00
1,Pune,100.50,delivered,2026-03-01T10:00:00
"""


def test_parse_rejects_bad_rows_with_reasons():
    good, bad = parse_orders(CSV)
    assert [o.order_id for o in good] == [1, 2, 3]
    assert sorted(b["reason"] for b in bad) == [
        "duplicate order_id",
        "non-positive amount",
        "parse error: InvalidOperation",
        "unknown status lost",
    ]


def test_city_names_and_status_are_normalised():
    good, _ = parse_orders(CSV)
    assert {o.city for o in good} == {"Pune", "Chennai"} and good[1].status == "delivered"


def test_daily_city_revenue_counts_only_delivered():
    good, _ = parse_orders(CSV)
    assert daily_city_revenue(good) == {("2026-03-01", "Pune"): (2, Decimal("150.00"))}


def test_cli_fails_when_reject_ratio_too_high(tmp_path):
    f = tmp_path / "o.csv"
    f.write_text(CSV)
    assert main(["--input", str(f), "--dry-run"]) == 2  # 4 of 7 rejected
    assert main(["--input", str(f), "--dry-run", "--max-reject-ratio", "0.9"]) == 0
