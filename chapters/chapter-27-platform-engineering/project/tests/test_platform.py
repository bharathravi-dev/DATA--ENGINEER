"""Chapter 27 tests: the golden-path kit, the engine, and the policy gate."""
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "policies"))
import policies
from platform_kit import cli, engine

COLS = [("order_id", "bigint", False), ("amount", "double", False), ("phone", "string", True)]


@pytest.fixture
def product(tmp_path):
    out = ROOT / "work" / "pytest_products"
    shutil.rmtree(out, ignore_errors=True)
    db = tmp_path / "src.db"
    with sqlite3.connect(db) as c:
        c.execute("CREATE TABLE orders (order_id INT, amount REAL, phone TEXT, updated_at INT)")
        c.executemany("INSERT INTO orders VALUES (?,?,?,?)", [(i, 10.0 * i, f"p{i}", i) for i in range(1, 51)])
    p = cli.new("orders", "t", "sqlite", "orders-team", "confidential", out, COLS, "order_id", str(db), "orders",
                "updated_at", repo_root=ROOT)
    yield p, db, tmp_path / "lake"
    shutil.rmtree(out, ignore_errors=True)


def test_scaffold_writes_every_file(product):
    p, _, _ = product
    for rel in ["product.yaml", "ingest.yaml", "transform.sql", "tests/test_product.py", ".github/workflows/ci.yml",
                "infra/main.tf", "RUNBOOK.md"]:
        assert (p / rel).exists(), rel
    cols = engine.load_yaml(p / "product.yaml")["output_port"]["columns"]
    assert [c for c in cols if c["pii"]][0]["masking"] == "hash"


def test_incremental_ingest_and_latest_version(product):
    p, db, lake = product
    assert engine.run(p, lake) == dict(ingested=50, silver_rows=50, failures=[])
    with sqlite3.connect(db) as c:
        c.execute("UPDATE orders SET amount = -1, updated_at = 100 WHERE order_id = 7")
        c.execute("INSERT INTO orders VALUES (51, 5.0, 'p51', 101)")
    r = engine.run(p, lake)
    assert r["ingested"] == 2 and r["silver_rows"] == 51
    silver = engine.read_delta(lake / "silver" / "orders_t")
    assert silver.loc[silver.order_id == 7, "amount"].item() == -1


def test_rerun_without_changes_ingests_nothing(product):
    p, _, lake = product
    engine.run(p, lake)
    assert engine.run(p, lake)["ingested"] == 0


def test_readiness_flags_only_what_the_team_owes(product):
    p, _, lake = product
    missing = [n for n, ok in cli.ready(p, lake) if not ok]
    assert missing == ["description written (no TODO)", "version >= 1.0.0 for prod"]


def test_check_catches_duplicate_keys(product):
    p, _, lake = product
    engine.run(p, lake)
    (p / "transform.sql").write_text("SELECT order_id, amount, phone FROM {bronze} UNION ALL "
                                     "SELECT order_id, amount, phone FROM {bronze} WHERE order_id = 1")
    engine.transform(p, lake)
    assert engine.check(p, lake) == ["order_id not unique (1 duplicates)"]


def test_policy_gate_on_committed_plan():
    plan = json.loads((ROOT / "infra/products/plan.json").read_text())
    v = policies.deny(plan)
    assert len(v) == 6 and all(x.startswith("module.marketing_exports") for x in v)


def test_policy_blocks_prod_bucket_delete():
    plan = {"resource_changes": [{"address": "aws_s3_bucket.x", "type": "aws_s3_bucket",
                                  "change": {"actions": ["delete"], "before": {"tags": {"env": "prod"}}, "after": None}}]}
    assert policies.deny(plan) == ["aws_s3_bucket.x: deleting a prod bucket needs a break-glass approval, not a plan"]


OPA = shutil.which("opa") or ("/home/user/tools/opa" if Path("/home/user/tools/opa").exists() else None)


@pytest.mark.skipif(not OPA, reason="opa not installed (brew install opa)")
def test_rego_and_python_mirror_agree():
    r = subprocess.run([OPA, "eval", "-f", "json", "-d", str(ROOT / "policies/terraform.rego"), "-i",
                        str(ROOT / "infra/products/plan.json"), "data.foodrun.terraform.deny"], capture_output=True, text=True)
    rego = sorted(json.loads(r.stdout)["result"][0]["expressions"][0]["value"])
    assert rego == policies.deny(json.loads((ROOT / "infra/products/plan.json").read_text()))


@pytest.mark.skipif(not OPA, reason="opa not installed (brew install opa)")
def test_rego_unit_tests():
    assert subprocess.run([OPA, "test", str(ROOT / "policies")], capture_output=True).returncode == 0
