import json
import re
from pathlib import Path

import yaml

from tools import check_guardrails

ROOT = Path(__file__).resolve().parent.parent


def test_all_guardrails_present():
    res = check_guardrails.run()
    missing = [(p, k) for p, r in res.items() for k, ok in r.items() if not ok]
    assert missing == []


def test_secret_scanner_catches_real_looking_keys():
    assert check_guardrails.secrets_in("aws_access_key_id = AKIAABCDEFGHIJKLMNOP")
    assert check_guardrails.secrets_in("https://x.blob.core.windows.net/c?sv=2024&sig=AbCdEfGhIjKlMnOpQrStUvWx%3D")
    assert not check_guardrails.secrets_in("SECRET = '<paste SAS here, do not save>'")


def test_adf_pipeline_references_datasets_terraform_creates():
    acts = json.loads((ROOT / "azure/adf/pipeline_activities.json").read_text())
    copy = acts[0]["typeProperties"]["activities"][0]
    tf = (ROOT / "azure/terraform/adf.tf").read_text()
    for ref in copy["inputs"] + copy["outputs"]:
        assert f'"{ref["referenceName"]}"' in tf
    assert copy["typeProperties"]["sink"]["type"] == "ParquetSink"


def test_gcp_statement_split_gives_three_statements():
    text = (ROOT / "gcp/bigquery/02_silver_gold.sql").read_text()
    parts = [p for p in re.split(r";\s*\n", text) if "CREATE" in p]
    assert len(parts) == 3
    wf = yaml.safe_load((ROOT / "gcp/workflows/foodrun_pipeline.yaml").read_text())
    assert [list(s)[0] for s in wf["main"]["steps"]] == ["init", "runEach", "countGold", "gate", "emptyGold", "done"]


def test_databricks_bundle_wiring():
    b = yaml.safe_load((ROOT / "databricks/databricks.yml").read_text())
    assert b["targets"]["dev"]["mode"] == "development"
    pipe = yaml.safe_load((ROOT / "databricks/resources/foodrun.pipeline.yml").read_text())["resources"]["pipelines"]
    job = yaml.safe_load((ROOT / "databricks/resources/foodrun.job.yml").read_text())["resources"]["jobs"]["foodrun_daily"]
    assert pipe["foodrun_pipeline"]["serverless"] is True
    lib = pipe["foodrun_pipeline"]["libraries"][0]["file"]["path"]
    assert (ROOT / "databricks/resources" / lib).resolve().exists()
    assert job["tasks"][0]["pipeline_task"]["pipeline_id"] == "${resources.pipelines.foodrun_pipeline.id}"
