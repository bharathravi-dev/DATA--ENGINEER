"""Lab 07: one Terraform module, several environments. dev and prod call modules/data_lake with different inputs
and keep separate state files; variable validation rejects bad input; and prod's settings protect its data when
someone runs destroy."""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import TF_DIR, WORK, boto, reset_cloud, tf  # noqa: E402

reset_cloud()
tf("init", "-input=false", where="bootstrap", show=False)
tf("apply", "-auto-approve", "-input=false", where="bootstrap", show=False)
print("== 1. apply dev and prod from the same module (about a minute each on the emulator) ==")
for env in ["dev", "prod"]:
    tf("init", "-input=false", "-reconfigure", "-backend-config=../../local.s3.tfbackend", where=f"envs/{env}", show=False)
    tf("apply", "-input=false", "-auto-approve", where=f"envs/{env}", grep=["Apply complete"])
    tf("apply", "-input=false", "-auto-approve", where=f"envs/{env}", show=False)   # emulator tag gap, see lab 06

print("\n== 2. same code, different settings ==")
s3 = boto("s3")
for env in ["dev", "prod"]:
    rule = s3.get_bucket_lifecycle_configuration(Bucket=f"foodrun-lake-{env}")["Rules"][0]
    tags = {t["Key"]: t["Value"] for t in s3.get_bucket_tagging(Bucket=f"foodrun-lake-{env}")["TagSet"]}
    print(f"    foodrun-lake-{env:4s}: raw expires after {rule['Expiration']['Days']:>2d} days, tags env={tags['env']} "
          f"team={tags['team']}")
keys = sorted(o["Key"] for o in s3.list_objects_v2(Bucket="foodrun-tfstate")["Contents"])
print("    state files:", keys, "(one per environment: a broken dev apply can't touch prod's state)")

print("\n== 3. variable validation catches mistakes at plan time ==")
bad = WORK / "tf-bad-env"
shutil.rmtree(bad, ignore_errors=True)
bad.mkdir(parents=True)
(bad / "main.tf").write_text(f'''
module "lake" {{
  source = "{TF_DIR / 'modules/data_lake'}"
  env    = "staging"
}}
provider "aws" {{
  region                      = "ap-south-1"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
}}
''')
sh_dir = str(bad)
tf("init", "-input=false", "-backend=false", where=sh_dir, show=False)
tf("validate", where=sh_dir, check=False, show=False)
tf("plan", "-input=false", where=sh_dir, grep=["Invalid value for variable", "env must be"], check=False)

print("\n== 4. destroy: dev may be torn down, prod protects its data ==")
for env in ["dev", "prod"]:
    s3.put_object(Bucket=f"foodrun-lake-{env}", Key="raw/orders/2026-03-01.json", Body=b'{"order_id": 1}')
tf("destroy", "-input=false", "-auto-approve", where="envs/dev", grep=["Destroy complete", "Error"], check=False)
code, _ = tf("destroy", "-input=false", "-auto-approve", where="envs/prod", grep=["BucketNotEmpty", "Destroy complete"], check=False)
left = [b["Name"] for b in s3.list_buckets()["Buckets"]]
print(f"    prod destroy exit code {code}; buckets left: {left}")
glue_dbs = [d["Name"] for d in boto("glue").get_databases()["DatabaseList"]]
roles = [r["RoleName"] for r in boto("iam").list_roles()["Roles"]]
print(f"    but the rest of prod is GONE: glue databases {glue_dbs}, roles {roles}")
print("    destroy deletes in dependency order and stops at the first error: a partial destroy.")
print("    prod has force_destroy = false, so a non-empty lake bucket can't be deleted by Terraform. Add")
print("    lifecycle { prevent_destroy = true } on critical resources and require approval for prod applies (lesson 08).")
