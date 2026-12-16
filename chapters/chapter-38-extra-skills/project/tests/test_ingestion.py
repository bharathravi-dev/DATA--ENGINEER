import asyncio

import pytest

from ingestion import make_messy_files
from ingestion.parse_excel import flatten_header, parse
from ingestion.parse_legacy import parse_csv, parse_fixed


@pytest.fixture(scope="module")
def inbox():
    stats = make_messy_files.make()
    return make_messy_files.INBOX, stats


def test_excel_reconciles(inbox):
    path, stats = inbox
    r = parse(path / "partner_orders_2026-12.xlsx")
    assert len(r["rows"]) == stats["excel"]["rows"] and r["reconciled"]
    assert r["skipped"]["subtotal"] == 3
    assert all(isinstance(x["gross"], float) for x in r["rows"])


def test_flatten_header_carries_merged_group():
    assert flatten_header(None, ["Amount (INR)", None, "City"], ["Gross", "Discount", None]) == \
        ["amount_inr_gross", "amount_inr_discount", "city_"]


def test_legacy_csv_and_fixed(inbox):
    path, stats = inbox
    c = parse_csv(path / "legacy_refunds.csv")
    assert c["encoding"] == "cp1252" and c["delimiter"] == ";"
    assert any(r["restaurant"] == "Café Mocha" for r in c["rows"])
    f = parse_fixed(path / "settlement_20261215.dat")
    assert f["count_ok"] and f["total_ok"]
    assert round(f["total_inr"] * 100) == stats["fixed"]["total_paise"]


def test_truncated_fixed_width_is_rejected(inbox, tmp_path):
    path, _ = inbox
    lines = (path / "settlement_20261215.dat").read_text().splitlines()
    bad = tmp_path / "cut.dat"
    bad.write_text("\n".join(lines[:50]) + "\n")
    with pytest.raises(ValueError):
        parse_fixed(bad)


def test_sftp_pull_behaviour(inbox):
    from ingestion.sftp_pull import lab
    runs = asyncio.run(lab(inbox[0]))
    assert len(runs[0]["pulled"]) == 3 and runs[1]["pulled"] == []
    assert runs[2]["skipped_unstable"] == ["partner_orders_2026-12-16.xlsx"]
    assert runs[2]["bad_checksum"] == ["settlement_20261216.dat"]
    assert runs[3]["unknown_host_key"].startswith("refused")
