"""Runnable checks for Chapter 18 exercise solutions 5, 9, 13 and 19. Exercise 9 needs the emulators (./emulators.sh start)."""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from iam_eval import evaluate  # noqa: E402

print("== ex5: Glue job policy ==")
L, G, K = "arn:aws:s3:::foodrun-lake-prod", "arn:aws:glue:ap-south-1:111122223333", "arn:aws:kms:ap-south-1:111122223333:key/lake-key"
policy = {"Version": "2012-10-17", "Statement": [
    {"Sid": "ListLake", "Effect": "Allow", "Action": "s3:ListBucket", "Resource": L,
     "Condition": {"StringLike": {"s3:prefix": ["curated/orders/*", "gold/city_revenue/*"]}}},
    {"Sid": "ReadCurated", "Effect": "Allow", "Action": "s3:GetObject", "Resource": f"{L}/curated/orders/*"},
    {"Sid": "WriteGold", "Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"], "Resource": f"{L}/gold/city_revenue/*"},
    {"Sid": "Catalog", "Effect": "Allow", "Action": ["glue:GetTable", "glue:UpdateTable", "glue:GetPartitions", "glue:BatchCreatePartition"],
     "Resource": [f"{G}:catalog", f"{G}:database/foodrun_gold", f"{G}:table/foodrun_gold/city_revenue"]},
    {"Sid": "Kms", "Effect": "Allow", "Action": ["kms:Decrypt", "kms:GenerateDataKey"], "Resource": K}]}
checks = [("s3:GetObject", f"{L}/curated/orders/order_date=2026-03-01/x.parquet", {}, "Allow"),
          ("s3:PutObject", f"{L}/gold/city_revenue/x.parquet", {}, "Allow"),
          ("s3:PutObject", f"{L}/curated/orders/x.parquet", {}, "ImplicitDeny"),
          ("s3:ListBucket", L, {"s3:prefix": "gold/city_revenue/2026"}, "Allow"),
          ("s3:ListBucket", L, {"s3:prefix": "raw/"}, "ImplicitDeny"),
          ("glue:UpdateTable", f"{G}:table/foodrun_gold/city_revenue", {}, "Allow"),
          ("glue:DeleteTable", f"{G}:table/foodrun_gold/city_revenue", {}, "ImplicitDeny"),
          ("kms:Decrypt", K, {}, "Allow")]
for a, r, c, exp in checks:
    got = evaluate([policy], a, r, c)[0]
    print(f"    {a:22s} {r.split(':::')[-1].split(':')[-1][:48]:48s} {got:12s} {'ok' if got == exp else 'UNEXPECTED'}")

print("\n== ex9: which shard gets 'Hyderabad'? ==")
h = int(hashlib.md5(b"Hyderabad").hexdigest(), 16)
half = 2 ** 128 // 2
print(f"    md5 = {h}; shard 0 ends at {half - 1} -> computed shardId-00000000000{0 if h < half else 1}")
try:
    from common import aws, reset_aws
    reset_aws()
    k = aws("kinesis")
    k.create_stream(StreamName="ex9", ShardCount=2)
    import time
    while k.describe_stream_summary(StreamName="ex9")["StreamDescriptionSummary"]["StreamStatus"] != "ACTIVE":
        time.sleep(0.2)
    print("    emulator says:", k.put_record(StreamName="ex9", Data=b"{}", PartitionKey="Hyderabad")["ShardId"])
except Exception as e:
    print("    (start the emulators to verify:", type(e).__name__, ")")

print("\n== ex13: copy only tier-1 cities (the Filter condition, evaluated per item) ==")
import adf_runner  # noqa: E402
from adf_runner import Ctx, evaluate as adf_eval  # noqa: E402


def evaluate_with_equals(expr, ctx):
    e = expr.strip().lstrip("@")
    if e.startswith("equals(") and e.endswith(")"):
        a, b = [adf_eval(x, ctx) for x in adf_runner._split_args(e[7:-1])]
        return a == b
    return adf_eval(expr, ctx)


cities = [{"city": "Pune", "tier": 1}, {"city": "Nashik", "tier": 2}, {"city": "Chennai", "tier": 1}]
cond = "@equals(item().tier, 1)"
kept = [c for c in cities if evaluate_with_equals(cond, Ctx({}, item=c))]
print(f"    Filter items=@activity('LookupCities').output.value condition={cond}")
print(f"    -> {[c['city'] for c in kept]} (then ForEach over @activity('FilterTier1').output.value)")

print("\n== ex19: all 20 workers on Spot, driver on-demand ==")
NODE, DISC, FEE, DAYS = 0.50, 0.70, 0.30, 30
workers = 20 * 3 * DAYS * (NODE * (1 - DISC) + FEE)
driver = 1 * 3 * DAYS * (NODE + FEE)
print(f"    workers USD {workers:,.0f} + driver USD {driver:,.0f} = USD {workers + driver:,.0f}/month (vs 1,440 + driver all on-demand)")
