"""Write the inline policies foodrun_aws.py attaches to aws/iam/*.json so they can be linted and reviewed.
Uses placeholder account 111122223333 and region ap-south-1."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import foodrun_aws as f  # noqa: E402

lab = f.Lab.__new__(f.Lab)
lab.region, lab.account = "ap-south-1", "111122223333"
lab.bucket = f"foodrun-lab-{lab.account}-{lab.region}"
for name, pol in [("glue_role_policy", lab._glue_policy()), ("sfn_role_policy", lab._sfn_policy())]:
    (HERE / f"{name}.json").write_text(json.dumps(pol, indent=2) + "\n")
    print("wrote", name)
