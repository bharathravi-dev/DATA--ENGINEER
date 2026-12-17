import os
import sys
from datetime import date, datetime
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import monitors  # noqa: E402
import pii  # noqa: E402
from quality import BatchFailed, Rule, apply_rules  # noqa: E402

ROWS = """SELECT * FROM (VALUES
  (1, 'Pune', 100.0, 'delivered', TIMESTAMP '2026-03-01 10:00:00', TIMESTAMP '2026-03-01 10:30:00'),
  (2, NULL,   50.0,  'delivered', TIMESTAMP '2026-03-01 11:00:00', NULL),
  (3, 'Pune', -5.0,  'delivered', TIMESTAMP '2026-03-01 12:00:00', NULL),
  (3, 'Pune', -5.0,  'delivered', TIMESTAMP '2026-03-01 12:00:00', NULL),
  (4, 'Delhi', 70.0, 'delivered', TIMESTAMP '2026-03-01 13:00:00', TIMESTAMP '2026-03-01 12:00:00'))
  t(order_id, city, amount, status, ordered_at, delivered_at)"""
RULES = [Rule("amount_positive", "amount > 0"), Rule("city_present", "city IS NOT NULL"),
         Rule("delivery_after_order", "delivered_at IS NULL OR delivered_at >= ordered_at", "warn")]


def test_rules_split_valid_and_quarantine():
    c = duckdb.connect()
    v, q, m = apply_rules(c, ROWS, RULES)
    assert sorted(x[0] for x in c.execute(f"SELECT order_id FROM {v}").fetchall()) == [1, 4]   # warn keeps order 4
    reasons = dict(c.execute(f"SELECT order_id, list_sort(reasons) FROM {q} ORDER BY 1, 2").fetchall())
    assert reasons[2] == ["city_present"] and m["rows_quarantined"] == 3
    assert m["violations"]["delivery_after_order"]["rows"] == 1 and m["violations"]["duplicate_key"]["rows"] == 1


def test_fail_rule_stops_batch():
    with pytest.raises(BatchFailed):
        apply_rules(duckdb.connect(), ROWS, [Rule("no_negatives", "amount > 0", "fail")])


def test_keyed_hash_and_masking():
    k1, k2 = os.urandom(32), os.urandom(32)
    assert pii.keyed_hash("A@x.com ", k1) == pii.keyed_hash("a@x.com", k1) != pii.keyed_hash("a@x.com", k2)
    assert pii.mask_email("diya@example.com") == "d***@example.com" and pii.mask_phone("+91 98765 43210") == "********3210"


def test_encryption_round_trip_and_wrong_key():
    kms, dek = pii.Kms(), os.urandom(32)
    blob = pii.encrypt_field("secret", dek, b"42")
    assert pii.decrypt_field(blob, kms.unwrap(kms.wrap(dek)), b"42") == "secret"
    with pytest.raises(Exception):
        pii.decrypt_field(blob, os.urandom(32), b"42")


def test_lineage_propagates_pii_and_finds_impact():
    cat = catalog.build({"raw_customers": {"email": ["a@b.com"] * 5, "name": ["X"] * 5, "phone": ["+91 9876543210"] * 5}})
    assert "PII.email" in cat["mart_customer_value"].tags["email"]
    assert "mart_city_revenue" not in {t for t, tb in cat.items() if tb.tags}
    assert catalog.downstream(cat, "raw_customers.city") == {"stg_customers.home_city", "mart_customer_value.home_city"}
    assert catalog.upstream(cat, "mart_city_revenue.revenue") == {"raw_orders.amount"}


def test_monitors():
    assert monitors.volume_anomaly([], 490, [1200, 1250, 1180])[0]
    assert not monitors.volume_anomaly([], 1150, [1200, 1250, 1180])[0]
    s = monitors.slo_report([True] * 29 + [False], 0.95)
    assert s["budget_events"] == 1.5 and s["budget_used_pct"] == 66.7
    assert monitors.freshness_ok(date(2026, 3, 7), datetime(2026, 3, 8, 5, 59))[0]
    assert not monitors.freshness_ok(date(2026, 3, 7), datetime(2026, 3, 8, 9, 40))[0]


def test_token_vault_forget():
    v = pii.TokenVault()
    t = v.tokenize("x@y.com")
    assert v.tokenize("x@y.com") == t and v.detokenize(t) == "x@y.com"
    v.forget("x@y.com")
    assert v.detokenize(t) is None
