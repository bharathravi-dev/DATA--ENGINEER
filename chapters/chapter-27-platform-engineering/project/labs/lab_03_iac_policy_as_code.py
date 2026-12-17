"""Lab 03 (lesson 03): infrastructure as code at scale = shared modules + policy as code in CI.

1. Three teams declare data products with ONE golden-path Terraform module (infra/modules/data_product).
2. `terraform plan` runs offline (no cloud calls: only creates), `terraform show -json` exports the plan.
3. Policies in Rego (policies/terraform.rego) are evaluated with OPA against the plan: the gate CI runs
   before `apply`. Unit tests for the policies run with `opa test`.
4. Without terraform/opa installed, the committed plan.json and the Python mirror (policies/policies.py) are used.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "policies"))
import policies
from common import title

TF = shutil.which("terraform") or ("/home/user/tools/terraform" if Path("/home/user/tools/terraform").exists() else None)
OPA = shutil.which("opa") or ("/home/user/tools/opa" if Path("/home/user/tools/opa").exists() else None)
PRODUCTS = ROOT / "infra" / "products"
env = dict(os.environ)
if Path("/home/user/tools/terraformrc").exists():
    env.setdefault("TF_CLI_CONFIG_FILE", "/home/user/tools/terraformrc")       # local provider mirror (sandbox)


def run(cmd, cwd=ROOT):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


title("1-2. Plan the infrastructure")
if TF:
    r = run([TF, "init", "-input=false", "-no-color"], PRODUCTS)
    r = run([TF, "plan", "-input=false", "-no-color", "-out=tfplan"], PRODUCTS)
    summary = [l for l in r.stdout.splitlines() if l.startswith("Plan:")]
    print(f"  terraform plan: {summary[0] if summary else r.stderr[-300:]}")
    (PRODUCTS / "plan.json").write_text(run([TF, "show", "-json", "tfplan"], PRODUCTS).stdout)
    (PRODUCTS / "tfplan").unlink()                       # binary plan: never commit it (it can hold secrets)
else:
    print("  terraform not installed: using the committed infra/products/plan.json")
plan = json.loads((PRODUCTS / "plan.json").read_text())
by_module = {}
for rc in plan["resource_changes"]:
    by_module.setdefault(rc.get("module_address", "root"), []).append(rc["type"])
for m, types in sorted(by_module.items()):
    print(f"  {m:<28} {len(types)} resources: {', '.join(sorted(set(t.replace('aws_', '') for t in types)))}")
print("  Same module, same shape for every product. marketing_exports has 2 fewer resources: it turned off")
print("  encryption with a variable. Modules make the right thing easy; policies make the wrong thing impossible.")

title("3. Policy gate (what CI runs between plan and apply)")
py = policies.deny(plan)
if OPA:
    r = run([OPA, "eval", "-f", "json", "-d", "policies/terraform.rego", "-i", str(PRODUCTS / "plan.json"),
             "data.foodrun.terraform.deny"])
    rego = sorted(json.loads(r.stdout)["result"][0]["expressions"][0]["value"])
    print(f"  OPA (Rego) and the Python mirror agree: {rego == py}")
    assert rego == py
    t = run([OPA, "test", "policies/"])
    print(f"  opa test policies/: {t.stdout.strip().splitlines()[-1]}")
else:
    print("  opa not installed (brew install opa): using policies/policies.py")
for m in py:
    print(f"  DENY {m}")
print(f"  {len(py)} violations, all in marketing_exports: the pipeline stops before apply; the other two products")
print("  are unaffected because each product has its own plan/state in a real setup (one root module per product).")

title("4. The fix")
fixed = json.loads(json.dumps(plan))
for rc in fixed["resource_changes"]:
    if rc.get("module_address") == "module.marketing_exports":
        after = rc["change"]["after"] or {}
        if rc["type"] == "aws_s3_bucket":
            after["tags"]["owner"] = "growth-analytics"
            after["tags_all"] = after["tags"]
        if rc["type"] == "aws_s3_bucket_public_access_block":
            for k in policies.PAB_KEYS:
                after[k] = True
fixed["resource_changes"].append({"address": "module.marketing_exports.aws_s3_bucket_server_side_encryption_configuration.this[0]",
                                  "module_address": "module.marketing_exports",
                                  "type": "aws_s3_bucket_server_side_encryption_configuration",
                                  "change": {"actions": ["create"], "after": {}}})
print(f"  after setting owner, public_read=false, kms_encryption=true: {policies.deny(fixed) or 'no violations'}")
assert policies.deny(fixed) == []
print("  In real life the team edits main.tf, re-plans, and the same gate passes. Exceptions are code too:")
print("  an allow-list file reviewed by the platform team, with an expiry date.")
