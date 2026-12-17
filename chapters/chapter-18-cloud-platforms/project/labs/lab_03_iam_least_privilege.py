"""Lab 03: IAM for data pipelines. Roles (not users with keys), a least-privilege policy for FoodRun's ingestion
job, a bucket policy that forces TLS, and how AWS decides Allow vs Deny, checked with a small evaluator
(iam_eval.py) and created for real in moto's IAM/STS."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import aws, reset_aws  # noqa: E402
from iam_eval import evaluate  # noqa: E402

LAKE = "arn:aws:s3:::foodrun-lake-prod"
ingest_policy = {"Version": "2012-10-17", "Statement": [
    {"Sid": "ListOnlyRawPrefix", "Effect": "Allow", "Action": "s3:ListBucket", "Resource": LAKE,
     "Condition": {"StringLike": {"s3:prefix": ["raw/orders/*"]}}},
    {"Sid": "ReadWriteRawOrders", "Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject"], "Resource": f"{LAKE}/raw/orders/*"},
    {"Sid": "UseLakeKey", "Effect": "Allow", "Action": ["kms:GenerateDataKey", "kms:Decrypt"],
     "Resource": "arn:aws:kms:ap-south-1:111122223333:key/lake-key"},
    {"Sid": "NoDeletesEver", "Effect": "Deny", "Action": ["s3:DeleteObject", "s3:DeleteObjectVersion"], "Resource": f"{LAKE}/*"},
]}
bucket_policy = {"Version": "2012-10-17", "Statement": [
    {"Sid": "DenyInsecureTransport", "Effect": "Deny", "Principal": "*", "Action": "s3:*", "Resource": [LAKE, f"{LAKE}/*"],
     "Condition": {"Bool": {"aws:SecureTransport": "false"}}},
]}
admin_policy = {"Version": "2012-10-17", "Statement": [{"Sid": "AdminAll", "Effect": "Allow", "Action": "*", "Resource": "*"}]}

TLS = {"aws:SecureTransport": "true"}
cases = [
    ("put a raw order file",            [ingest_policy, bucket_policy], "s3:PutObject",  f"{LAKE}/raw/orders/2026-03-01/o.json", TLS),
    ("read curated (not its job)",      [ingest_policy, bucket_policy], "s3:GetObject",  f"{LAKE}/curated/orders/x.parquet", TLS),
    ("list raw/orders/",                [ingest_policy, bucket_policy], "s3:ListBucket", LAKE, dict(TLS, **{"s3:prefix": "raw/orders/2026-03-01/"})),
    ("list the whole bucket",           [ingest_policy, bucket_policy], "s3:ListBucket", LAKE, dict(TLS, **{"s3:prefix": ""})),
    ("delete a raw file",               [ingest_policy, bucket_policy], "s3:DeleteObject", f"{LAKE}/raw/orders/2026-03-01/o.json", TLS),
    ("put over plain HTTP",             [ingest_policy, bucket_policy], "s3:PutObject",  f"{LAKE}/raw/orders/o.json", {"aws:SecureTransport": "false"}),
    ("drop a Glue table",               [ingest_policy, bucket_policy], "glue:DeleteTable", "arn:aws:glue:ap-south-1:111122223333:table/raw/orders", TLS),
    ("ADMIN deletes over HTTPS",        [admin_policy, bucket_policy],  "s3:DeleteObject", f"{LAKE}/raw/x", TLS),
    ("ADMIN reads over plain HTTP",     [admin_policy, bucket_policy],  "s3:GetObject",  f"{LAKE}/raw/x", {"aws:SecureTransport": "false"}),
]
print("== evaluation: explicit Deny > Allow > implicit Deny ==")
for label, pols, action, res, ctx in cases:
    decision, sid = evaluate(pols, action, res, ctx)
    print(f"    {label:30s} {action:18s} -> {decision:12s} {('(' + sid + ')') if sid else ''}")

print("\n== the same role created in AWS IAM (moto): a role, assumed by a service, no long-lived keys ==")
reset_aws()
iam, sts = aws("iam"), aws("sts")
trust = {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": {"Service": "glue.amazonaws.com"}, "Action": "sts:AssumeRole"}]}
role = iam.create_role(RoleName="foodrun-ingest-job", AssumeRolePolicyDocument=json.dumps(trust),
                       Description="Glue job that lands raw orders", MaxSessionDuration=3600)["Role"]
iam.put_role_policy(RoleName="foodrun-ingest-job", PolicyName="ingest-least-privilege", PolicyDocument=json.dumps(ingest_policy))
print("    role:", role["Arn"])
print("    trust policy: who may assume it ->", trust["Statement"][0]["Principal"])
print("    inline policies:", iam.list_role_policies(RoleName="foodrun-ingest-job")["PolicyNames"])
creds = sts.assume_role(RoleArn=role["Arn"], RoleSessionName="ingest-2026-03-01")["Credentials"]
print("    sts:AssumeRole -> temporary credentials, key id", creds["AccessKeyId"][:4] + "...", "expires", creds["Expiration"])
print("""
Rules of thumb:
  * Workloads use ROLES (EC2 instance profiles, Glue/EMR/Lambda execution roles, EKS IRSA / Pod Identity) and get
    temporary credentials; humans use SSO (IAM Identity Center). No access keys in code or notebooks.
  * Scope by action AND resource (bucket + prefix, table, key); add conditions (TLS, VPC endpoint, org id).
  * Use explicit Deny for guardrails (no deletes, no unencrypted uploads); use SCPs for account-wide guardrails.
  * Lake Formation (or Unity Catalog on Databricks) adds table/column/row permissions on top of S3 permissions.
  * Access Analyzer can generate a least-privilege policy from CloudTrail activity. ⚠️ moto does not ENFORCE policies:
    the decisions above come from iam_eval.py.""")
