from datetime import datetime

from openpyxl import load_workbook

import build_dashboard
import checks
import deliver
import excel_report
import pdf_report
import perf_lab
import rls


def test_dashboard_builds_and_passes_checks(tmp_path):
    payload = build_dashboard.build(tmp_path / "d.html")
    assert (tmp_path / "d.html").read_text().count("FoodRun executive dashboard") >= 1
    assert all(ok for _, ok, _ in checks.run_all(payload))


def test_checks_catch_broken_dashboards(tmp_path):
    payload = build_dashboard.build(tmp_path / "d.html")
    payload["cities"]["All"]["kpis"][0]["value"] *= 1.03
    payload["cities"]["All"]["daily"].pop(10)
    results = {n: ok for n, ok, _ in checks.run_all(payload, now=datetime(2026, 11, 20))}
    assert results == {"reconcile net revenue to raw": False, "rollup == fact via semantic layer": True,
                       "freshness": False, "sanity ranges": True, "no missing days": False}


def test_city_kpis_add_up_to_all():
    payload = build_dashboard.build()
    rev = lambda c: [k for k in payload["cities"][c]["kpis"] if k["key"] == "net_revenue"][0]["value"]
    assert abs(sum(rev(c) for c in ["Bengaluru", "Chennai", "Hyderabad", "Pune"]) - rev("All")) < 0.01


def test_excel_report(tmp_path):
    wb = load_workbook(excel_report.build(tmp_path))
    assert wb.sheetnames == ["Summary", "By city", "Daily", "Definitions"]
    assert wb["Summary"]["D5"].value == "=B5/C5-1"          # live formula, not a pasted number
    assert len(wb["Daily"]._charts) == 1
    assert wb["By city"].max_row == 5


def test_pdf_report(tmp_path):
    p = pdf_report.build(tmp_path)
    data = p.read_bytes()
    assert data[:4] == b"%PDF" and data.count(b"/Type /Page\n") + data.count(b"/Type /Page ") >= 1


def test_delivery_sends_email_and_slack():
    deliver.RECEIVED["emails"].clear(); deliver.RECEIVED["slack"].clear()
    r = deliver.deliver(local=True)
    m = deliver.RECEIVED["emails"][0]
    assert sorted(a.get_filename().split(".")[-1] for a in m.iter_attachments()) == ["pdf", "xlsx"]
    assert r["slack_status"] == 200 and "net revenue" in deliver.RECEIVED["slack"][0]["text"]


def test_rls_never_widens_access():
    assert rls.apply_rls("pune.manager@foodrun.example", {"city": ["Pune", "Chennai"]})["city"] == ["Pune"]
    assert rls.apply_rls("stranger@evil.example", {"city": "Pune"})["city"] == ["__no_access__"]


def test_rollup_gives_same_answers_and_is_faster():
    import duckdb
    con = duckdb.connect()
    perf_lab.setup(con, n=1_000_000)
    perf_lab.build_rollup(con)
    raw, agg = perf_lab.time_dashboard(con, "v_raw", 2), perf_lab.time_dashboard(con, "agg", 2)
    assert agg < raw
    for sql in perf_lab.TILES.values():
        a = sorted(con.execute(sql.format(t="v_raw")).fetchall(), key=str)
        b = sorted(con.execute(sql.format(t="agg")).fetchall(), key=str)
        assert [[round(float(x), 2) if not isinstance(x, str) and not hasattr(x, "year") else x for x in r] for r in a] == \
               [[round(float(x), 2) if not isinstance(x, str) and not hasattr(x, "year") else x for x in r] for r in b]
