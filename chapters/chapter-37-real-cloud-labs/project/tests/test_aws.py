import json
import re

import pytest
import sqlglot

from tools.lint_iam import lint

moto = pytest.importorskip("moto")
ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent


@pytest.fixture
def aws(monkeypatch):
    for k, val in {"AWS_ACCESS_KEY_ID": "testing", "AWS_SECRET_ACCESS_KEY": "testing",
                   "AWS_DEFAULT_REGION": "ap-south-1", "FOODRUN_ALERT_EMAIL": "alerts@example.com"}.items():
        monkeypatch.setenv(k, val)
    with moto.mock_aws():
        import foodrun_aws
        yield foodrun_aws.Lab("ap-south-1")


def test_deploy_upload_teardown_leaves_nothing(aws):
    aws.budget()
    aws.budget()  # idempotent
    aws.deploy()
    aws.deploy()  # idempotent
    assert aws.upload() == 9
    assert len(aws.audit()) == 9
    aws.run(wait=False)
    aws.teardown()
    assert aws.audit() == []


def test_bucket_is_locked_down(aws):
    aws.deploy()
    s3 = aws.c("s3")
    pab = s3.get_public_access_block(Bucket=aws.bucket)["PublicAccessBlockConfiguration"]
    assert all(pab.values())
    rules = s3.get_bucket_lifecycle_configuration(Bucket=aws.bucket)["Rules"]
    assert {r["ID"] for r in rules} == {"athena-results-3d", "everything-30d"}
    wg = aws.c("athena").get_work_group(WorkGroup="foodrun-lab")["WorkGroup"]["Configuration"]
    assert wg["BytesScannedCutoffPerQuery"] == 1_000_000_000


def test_state_machine_shape():
    asl = json.loads((ROOT / "aws/stepfunctions/pipeline.asl.json").read_text())
    st = asl["States"]
    assert asl["StartAt"] == "RunGlueSilver"
    assert st["RunGlueSilver"]["Resource"].endswith("startJobRun.sync")
    tasks = [s for s in st.values() if s["Type"] == "Task" and "athena:startQueryExecution" in s["Resource"]]
    assert len(tasks) == 5 and all("Catch" in t and "Retry" in t for t in tasks)
    assert st["GoldNotEmpty"]["Type"] == "Choice"
    # every Next points to a real state
    for s in st.values():
        for nxt in [s.get("Next"), s.get("Default")] + [c["Next"] for c in s.get("Choices", []) + s.get("Catch", [])]:
            assert nxt is None or nxt in st


def _norm(sql: str) -> str:
    return sqlglot.parse_one(sql, read="athena").sql(dialect="athena", normalize=True)


def test_gold_refresh_sql_matches_checked_logic():
    from tools.check_sql import blocks
    checked = dict(blocks((ROOT / "aws/athena/02_silver_gold.sql").read_text()))
    refresh = (ROOT / "aws/athena/03_gold_refresh.sql").read_text()
    inserts = dict(re.findall(r"INSERT INTO foodrun_gold\.(\w+)\s*\n(.*?);", refresh, re.S))
    assert _norm(inserts["daily_city"]) == _norm(checked["gold.daily_city"])
    assert _norm(inserts["top_restaurants"]) == _norm(checked["gold.top_restaurants"])


def test_iam_policies_have_no_wildcards():
    for p in (ROOT / "aws/iam").glob("*.json"):
        assert lint(json.loads(p.read_text())) == [], p.name
    assert len(lint(json.loads((ROOT / "fixtures/bad_policy.json").read_text()))) == 7
