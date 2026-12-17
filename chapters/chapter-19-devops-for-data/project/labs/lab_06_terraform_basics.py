"""Lab 06: Terraform basics against a local AWS emulator (moto): providers, resources, the plan/apply cycle,
state in an S3 backend with locking, outputs, idempotent re-runs, and drift detection."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import TF_ENV, boto, reset_cloud, tf  # noqa: E402

reset_cloud()
print("== 0. bootstrap: the bucket that will hold Terraform state (local state for this one) ==")
tf("init", "-input=false", where="bootstrap", grep="successfully initialized")
tf("apply", "-auto-approve", "-input=false", where="bootstrap", grep="Apply complete")

print("\n== 1. init: download providers, configure the S3 backend ==")
tf("init", "-input=false", "-reconfigure", "-backend-config=../../local.s3.tfbackend", grep=["backend", "Installed", "successfully"])

print("\n== 2. plan: what will change? ==")
tf("plan", "-input=false", "-out=tfplan", grep=["will be created", "Plan:"])

print("\n== 3. apply the saved plan (exactly what was reviewed) ==")
tf("apply", "-input=false", "tfplan", grep=["Apply complete"])
tf("output", "-json", "lake")

print("\n== 4. state: Terraform's record of what it manages, stored in S3 ==")
tf("state", "list")
s3 = boto("s3")
obj = s3.get_object(Bucket="foodrun-tfstate", Key="dev/terraform.tfstate")
state = json.loads(obj["Body"].read())
print(f"    s3://foodrun-tfstate/dev/terraform.tfstate: serial {state['serial']}, {len(state['resources'])} resources,"
      f" terraform {state['terraform_version']}")
print("    State can contain secrets (passwords, keys): encrypt the bucket, restrict access, never commit it to git.")

print("\n== 5. run plan again: it should say 'No changes' (declarative + idempotent) ==")
code, _ = tf("plan", "-input=false", "-detailed-exitcode", grep=["No changes", "Plan:", '+ "env"'], check=False)
if code == 2:
    print("    Emulator gap: moto ignores tags sent inside CreateBucket, so the first plan wants to add them (real AWS")
    print("    stores them and shows No changes). One more apply sets them with PutBucketTagging; then it converges:")
    tf("apply", "-input=false", "-auto-approve", grep=["Apply complete"])
    tf("plan", "-input=false", "-detailed-exitcode", grep=["No changes", "Plan:"], check=False)

print("\n== 6. drift: someone suspends versioning in the console ==")
s3.put_bucket_versioning(Bucket="foodrun-lake-dev", VersioningConfiguration={"Status": "Suspended"})
code, _ = tf("plan", "-input=false", "-detailed-exitcode", grep=["status", "Plan:"], check=False)
print(f"    plan exit code {code} (2 = changes present). A scheduled 'plan -detailed-exitcode' job detects drift like this.")
tf("apply", "-input=false", "-auto-approve", grep=["Apply complete"])
print("    versioning now:", s3.get_bucket_versioning(Bucket="foodrun-lake-dev")["Status"])

print("\n== 7. locking: while one apply holds the lock, a second one must wait ==")
s3.put_object(Bucket="foodrun-tfstate", Key="dev/terraform.tfstate.tflock",
              Body=json.dumps({"ID": "demo-lock", "Operation": "OperationTypeApply", "Who": "colleague@laptop"}).encode())
tf("plan", "-input=false", "-lock-timeout=3s", grep=["Error acquiring the state lock", "Who:", "Operation:"], check=False)
s3.delete_object(Bucket="foodrun-tfstate", Key="dev/terraform.tfstate.tflock")
print("    (use_lockfile = true writes <key>.tflock with a conditional PUT; 'terraform force-unlock <ID>' only if a crashed")
print("    run left a stale lock and you're sure nobody is running)")
assert TF_ENV
