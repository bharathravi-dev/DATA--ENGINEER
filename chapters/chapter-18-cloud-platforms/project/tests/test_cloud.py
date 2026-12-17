"""Chapter 18 tests. No emulator needed: moto's in-process mock (mock_aws) replaces AWS for the handler test."""
import csv
import importlib
import io
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(HERE), str(HERE / "functions")]
from adf_runner import Ctx, evaluate as adf_eval  # noqa: E402
from iam_eval import evaluate  # noqa: E402

POL = {"Statement": [
    {"Sid": "A", "Effect": "Allow", "Action": "s3:*Object", "Resource": "arn:aws:s3:::b/raw/*"},
    {"Sid": "D", "Effect": "Deny", "Action": "s3:DeleteObject", "Resource": "*"},
    {"Sid": "T", "Effect": "Deny", "Action": "s3:*", "Resource": "*", "Condition": {"Bool": {"aws:SecureTransport": "false"}}}]}


@pytest.mark.parametrize("action,res,ctx,expected", [
    ("s3:GetObject", "arn:aws:s3:::b/raw/x", {"aws:SecureTransport": "true"}, "Allow"),
    ("s3:GetObject", "arn:aws:s3:::b/curated/x", {"aws:SecureTransport": "true"}, "ImplicitDeny"),
    ("s3:DeleteObject", "arn:aws:s3:::b/raw/x", {"aws:SecureTransport": "true"}, "ExplicitDeny"),
    ("s3:GetObject", "arn:aws:s3:::b/raw/x", {"aws:SecureTransport": "false"}, "ExplicitDeny"),
    ("S3:GETOBJECT", "arn:aws:s3:::b/raw/x", {"aws:SecureTransport": "true"}, "Allow"),      # actions are case-insensitive
])
def test_iam_evaluation(action, res, ctx, expected):
    assert evaluate([POL], action, res, ctx)[0] == expected


def test_adf_expressions():
    c = Ctx({"runDate": "2026-03-01"}, item={"city": "Pune"})
    assert adf_eval("@concat(item().city, '/', formatDateTime(pipeline().parameters.runDate, 'yyyyMMdd'))", c) == "Pune/20260301"
    assert adf_eval("@formatDateTime(addDays('2026-03-01T02:00:00', -1), 'yyyy-MM-dd')", c) == "2026-02-28"
    assert adf_eval("@toLower(item().city)", c) == "pune"


@pytest.fixture
def aws_mock(monkeypatch):
    from moto import mock_aws
    for k, v in {"AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "x", "AWS_DEFAULT_REGION": "ap-south-1"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("AWS_ENDPOINT", raising=False)
    with mock_aws():
        yield


def test_landing_handler_idempotent_and_quarantines(aws_mock):
    import boto3
    s3, glue = boto3.client("s3"), boto3.client("glue")
    s3.create_bucket(Bucket="lake", CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
    glue.create_database(DatabaseInput={"Name": "foodrun_curated"})
    glue.create_table(DatabaseName="foodrun_curated", TableInput={"Name": "orders", "PartitionKeys": [
        {"Name": "order_date", "Type": "string"}, {"Name": "city", "Type": "string"}], "StorageDescriptor": {"Location": "s3://lake/curated/orders/"}})
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerows([["order_id", "restaurant_id", "amount", "status", "ordered_at"],
                 [1, 3, 250.0, "delivered", "2026-03-01T10:00:00"], [2, 3, -5, "delivered", "2026-03-01T11:00:00"],
                 [3, 4, 100.0, "lost", "2026-03-01T12:00:00"], [4, 4, 99.5, "cancelled", "2026-03-02T00:10:00"]])
    s3.put_object(Bucket="lake", Key="landing/orders/Pune/orders 2026-03-01.csv", Body=buf.getvalue().encode())
    lh = importlib.reload(importlib.import_module("landing_handler"))
    ev = {"Records": [{"s3": {"bucket": {"name": "lake"}, "object": {"key": "landing/orders/Pune/orders+2026-03-01.csv"}}}]}
    r1 = lh.handler(ev)["results"][0]
    assert (r1["good"], r1["bad"], r1["new_partitions"]) == (2, 2, 2)      # 2 good rows on 2 dates, 2 quarantined
    r2 = lh.handler(ev)["results"][0]
    assert r2["new_partitions"] == 0
    keys = sorted(o["Key"] for o in s3.list_objects_v2(Bucket="lake", Prefix="curated/")["Contents"])
    assert keys == ["curated/orders/order_date=2026-03-01/city=Pune/orders 2026-03-01.parquet",
                    "curated/orders/order_date=2026-03-02/city=Pune/orders 2026-03-01.parquet"]
