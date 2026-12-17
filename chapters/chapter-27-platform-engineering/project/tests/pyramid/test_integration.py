"""Integration tests: the whole pipeline on small fixture files (DuckDB, seconds)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import pipeline_under_test as p

ORDERS = """event_id,order_id,type,city,restaurant_id,amount
1,10,placed,pune,5,500
2,10,delivered,pune,5,500
3,11,placed,Bangalore,6,300
4,11,delivered,Bangalore,6,300
5,11,refunded,Bangalore,6,100
6,12,delivered,Pune,999,250
"""
RESTAURANTS = """restaurant_id,name,city,cuisine
5,R005,Pune,Pizza
6,R006,Bengaluru,Biryani
"""


def fixtures(tmp_path):
    (tmp_path / "o.csv").write_text(ORDERS)
    (tmp_path / "r.csv").write_text(RESTAURANTS)
    return tmp_path / "o.csv", tmp_path / "r.csv"


def test_every_order_event_reaches_silver(tmp_path):
    silver, _ = p.run(*fixtures(tmp_path))
    assert len(silver) == 6            # restaurant 999 is new (not in the dimension yet): keep the order


def test_gold_matches_hand_calculation(tmp_path):
    _, gold = p.run(*fixtures(tmp_path))
    assert dict(zip(gold.city, gold.net_revenue)) == {"Bengaluru": 200.0, "Pune": 750.0}
