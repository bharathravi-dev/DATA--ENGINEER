"""Check that every cloud's lab code has its cost and safety guard rails BEFORE you deploy it.

A lab is "safe to deploy" when, for its platform:
  budget      a budget / resource monitor with alerts exists in the code
  expiry      data expires on its own (lifecycle rule / table expiration / retention)
  timeout     jobs and queries have a time or bytes cap
  paused      schedules start paused or disabled (you run by hand while learning)
  no_public   storage cannot be made public
  teardown    there is a teardown path that ends with an audit
  no_secrets  no access keys, SAS tokens or passwords in the files

These are static checks on the files (regex and JSON/YAML parsing). They catch the common
omissions; they do not prove the deployed resources match.

    python tools/check_guardrails.py          # prints a table, writes results/guardrails.md
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def read(*parts: str) -> str:
    return "\n".join(p.read_text() for part in parts for p in sorted(ROOT.glob(part)) if p.is_file())


def has(text: str, pattern: str) -> bool:
    return re.search(pattern, text, re.S | re.I) is not None


SECRET_PATTERNS = [
    r"AKIA[0-9A-Z]{16}",                          # AWS access key id
    r"sig=[A-Za-z0-9%]{20,}",                     # Azure SAS signature
    r"(?i)password\s*[:=]\s*['\"][^'\"<]{6,}",    # literal passwords (placeholders in <> are fine)
    r"-----BEGIN (RSA |EC )?PRIVATE KEY-----",
    r"dapi[0-9a-f]{32}",                          # Databricks PAT
]


def secrets_in(text: str) -> list[str]:
    return [p for p in SECRET_PATTERNS if re.search(p, text)]


def check_aws() -> dict:
    tf = read("aws/terraform/*.tf")
    asl = json.loads((ROOT / "aws/stepfunctions/pipeline.asl.json").read_text())
    script = read("aws/scripts/*.py")
    return {
        "budget": has(tf, r'resource\s+"aws_budgets_budget"') and has(tf, "notification"),
        "expiry": has(tf, r"expiration\s*{\s*days"),
        "timeout": has(tf, r"timeout\s*=\s*\d+") and has(tf, "bytes_scanned_cutoff_per_query")
                   and "TimeoutSeconds" in asl,
        "paused": has(tf, r'state\s*=\s*"DISABLED"'),
        "no_public": has(tf, r"block_public_policy\s*=\s*true"),
        "teardown": "def teardown" in script and "def audit" in script,
        "no_secrets": not secrets_in(tf + script + json.dumps(asl)),
    }


def check_azure() -> dict:
    tf = read("azure/terraform/*.tf")
    adf = json.loads((ROOT / "azure/adf/pipeline_activities.json").read_text())
    copy = adf[0]["typeProperties"]["activities"][0]
    sh = read("azure/scripts/*.sh")
    sql = read("azure/fabric/*.sql")
    return {
        "budget": has(tf, r'resource\s+"azurerm_consumption_budget_'),
        "expiry": has(tf, "delete_after_days_since_modification"),
        "timeout": "timeout" in copy.get("policy", {}),
        "paused": True,  # no schedule trigger is created at all
        "no_public": has(tf, r"allow_nested_items_to_be_public\s*=\s*false"),
        "teardown": "teardown)" in sh and "audit)" in sh,
        "no_secrets": not secrets_in(tf + sh + sql),
    }


def check_gcp() -> dict:
    tf = read("gcp/terraform/*.tf")
    wf = yaml.safe_load((ROOT / "gcp/workflows/foodrun_pipeline.yaml").read_text())
    sh = read("gcp/scripts/*.sh")
    return {
        "budget": has(tf, r'resource\s+"google_billing_budget"'),
        "expiry": has(tf, r"lifecycle_rule") and has(tf, "default_table_expiration_ms"),
        "timeout": "maximumBytesBilled" in json.dumps(wf),
        "paused": has(tf, r"paused\s*=\s*true"),
        "no_public": has(tf, r'public_access_prevention\s*=\s*"enforced"'),
        "teardown": "teardown)" in sh and "audit)" in sh,
        "no_secrets": not secrets_in(tf + sh),
    }


def check_databricks() -> dict:
    job = yaml.safe_load((ROOT / "databricks/resources/foodrun.job.yml").read_text())["resources"]["jobs"]["foodrun_daily"]
    pipe = yaml.safe_load((ROOT / "databricks/resources/foodrun.pipeline.yml").read_text())["resources"]["pipelines"]["foodrun_pipeline"]
    text = read("databricks/**/*.yml", "databricks/*.yml", "databricks/src/*.sql")
    return {
        "budget": True,  # Free Edition cannot bill; the fair-use quota is the cap
        "expiry": True,  # Free Edition: storage is free; destroy drops pipeline tables
        "timeout": job.get("timeout_seconds", 0) > 0 and pipe.get("continuous") is False,
        "paused": job["schedule"]["pause_status"] == "PAUSED",
        "no_public": True,
        "teardown": "bundle destroy" in read("databricks/databricks.yml"),
        "no_secrets": not secrets_in(text),
    }


def check_snowflake() -> dict:
    s = read("snowflake/*.sql")
    code = re.sub(r"--[^\n]*", "", s)  # comments may mention bad settings on purpose
    return {
        "budget": has(s, r"CREATE\s+(OR\s+REPLACE\s+)?RESOURCE\s+MONITOR") and has(s, r"DO\s+SUSPEND"),
        "expiry": has(s, r"DATA_RETENTION_TIME_IN_DAYS\s*=\s*1"),
        "timeout": has(s, r"AUTO_SUSPEND\s*=\s*60") and has(s, "STATEMENT_TIMEOUT_IN_SECONDS"),
        "paused": not has(code, r"TARGET_LAG\s*=\s*'\d+\s*(second|minute)"),  # no minute-level lag
        "no_public": True,
        "teardown": has(s, r"DROP\s+DATABASE") and has(s, r"SHOW\s+WAREHOUSES"),
        "no_secrets": not secrets_in(s),
    }


CHECKS = {"aws": check_aws, "azure": check_azure, "gcp": check_gcp, "databricks": check_databricks, "snowflake": check_snowflake}
RULES = ["budget", "expiry", "timeout", "paused", "no_public", "teardown", "no_secrets"]


def run() -> dict:
    return {name: fn() for name, fn in CHECKS.items()}


def main() -> int:
    res = run()
    lines = ["| platform | " + " | ".join(RULES) + " |", "|---" * (len(RULES) + 1) + "|"]
    for p, r in res.items():
        lines.append(f"| {p} | " + " | ".join("ok" if r[k] else "MISSING" for k in RULES) + " |")
    md = "\n".join(lines)
    print(md)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "guardrails.md").write_text("# Lab guard rails\n\n" + md + "\n")
    missing = sum(not ok for r in res.values() for ok in r.values())
    print(f"\n{missing} missing guard rails")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
