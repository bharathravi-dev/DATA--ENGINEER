"""Unit tests: pure functions, no I/O, milliseconds each."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import pipeline_under_test as p


def test_delivered_counts_positive():
    assert p.net_amount("delivered", 100.0) == 100.0


def test_refund_counts_negative():
    assert p.net_amount("refunded", 40.0) == -40.0


def test_placed_and_cancelled_count_zero():
    assert p.net_amount("placed", 100.0) == 0.0 and p.net_amount("cancelled", 100.0) == 0.0


def test_city_aliases():
    assert p.normalise_city(" bangalore ") == "Bengaluru" and p.normalise_city("Bombay") == "Mumbai"


def test_city_title_case_and_spaces():
    assert p.normalise_city("new   delhi") == "Delhi" and p.normalise_city("pune") == "Pune"


def test_city_none():
    assert p.normalise_city(None) is None
