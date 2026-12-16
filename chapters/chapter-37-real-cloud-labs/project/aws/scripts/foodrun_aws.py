"""FoodRun on AWS without Terraform: deploy, load, run, verify, audit and tear down.

Terraform in aws/terraform/ is the main path. This script does the same with boto3 so you can
(a) see every API call that Terraform hides, and (b) clean up even if Terraform state is lost.
tests/test_aws.py runs deploy -> upload -> audit -> teardown -> audit against moto (a local AWS
fake), so the logic is checked, but nothing here has run against a real account.

    export AWS_PROFILE=foodrun-lab AWS_REGION=ap-south-1
    export FOODRUN_ALERT_EMAIL=you@example.com      # budget alerts go here
    python aws/scripts/foodrun_aws.py budget        # FIRST: a $5 monthly budget with alerts
    python aws/scripts/foodrun_aws.py deploy        # bucket, Glue DBs + job, IAM roles, Athena workgroup, state machine
    python aws/scripts/foodrun_aws.py upload        # data/raw -> s3://bucket/raw
    python aws/scripts/foodrun_aws.py tables        # Athena DDL (aws/athena/01_raw_tables.sql)
    python aws/scripts/foodrun_aws.py run           # start the state machine and wait
    python aws/scripts/foodrun_aws.py verify        # compare Athena gold with common/reference.py
    python aws/scripts/foodrun_aws.py teardown      # delete everything, then audit
    python aws/scripts/foodrun_aws.py audit         # list anything still left (should print nothing)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

ROOT = Path(__file__).resolve().parents[2]
TAGS = {"project": "foodrun-lab", "owner": "student", "ttl": "teardown-same-day"}
GLUE_DBS = ["foodrun_raw", "foodrun_silver", "foodrun_gold"]
GLUE_JOB = "foodrun-silver"
WORKGROUP = "foodrun-lab"
STATE_MACHINE = "foodrun-pipeline"
GLUE_ROLE = "foodrun-glue-role"
SFN_ROLE = "foodrun-sfn-role"
BUDGET = "foodrun-lab-monthly"


class Lab:
    def __init__(self, region: str | None = None, session: boto3.Session | None = None):
        self.s = session or boto3.Session(region_name=region or os.environ.get("AWS_REGION", "ap-south-1"))
        self.region = self.s.region_name
        self.account = self.s.client("sts").get_caller_identity()["Account"]
        self.bucket = f"foodrun-lab-{self.account}-{self.region}"

    def c(self, name: str):
        return self.s.client(name)

    # ---------- budget first ----------
    def budget(self, limit_usd: float = 5.0, email: str | None = None) -> None:
        email = email or os.environ.get("FOODRUN_ALERT_EMAIL")
        if not email:
            sys.exit("set FOODRUN_ALERT_EMAIL so the budget can warn you")
        notes = []
        for pct, kind in [(50, "ACTUAL"), (80, "ACTUAL"), (100, "FORECASTED")]:
            notes.append({
                "Notification": {"NotificationType": kind, "ComparisonOperator": "GREATER_THAN",
                                 "Threshold": pct, "ThresholdType": "PERCENTAGE"},
                "Subscribers": [{"SubscriptionType": "EMAIL", "Address": email}],
            })
        try:
            self.c("budgets").create_budget(
                AccountId=self.account,
                Budget={"BudgetName": BUDGET, "BudgetType": "COST", "TimeUnit": "MONTHLY",
                        "BudgetLimit": {"Amount": f"{limit_usd:.2f}", "Unit": "USD"}},
                NotificationsWithSubscribers=notes,
            )
            print(f"budget {BUDGET}: ${limit_usd:.2f}/month, alerts at 50%, 80% actual and 100% forecast")
        except ClientError as e:
            if "DuplicateRecord" not in str(e):
                raise
            print(f"budget {BUDGET} already exists")

    # ---------- deploy ----------
    def deploy(self) -> None:
        s3 = self.c("s3")
        kw = {} if self.region == "us-east-1" else {"CreateBucketConfiguration": {"LocationConstraint": self.region}}
        try:
            s3.create_bucket(Bucket=self.bucket, **kw)
        except ClientError as e:
            if e.response["Error"]["Code"] not in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
                raise
        s3.put_public_access_block(Bucket=self.bucket, PublicAccessBlockConfiguration={
            "BlockPublicAcls": True, "IgnorePublicAcls": True, "BlockPublicPolicy": True, "RestrictPublicBuckets": True})
        s3.put_bucket_encryption(Bucket=self.bucket, ServerSideEncryptionConfiguration={
            "Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]})
        s3.put_bucket_lifecycle_configuration(Bucket=self.bucket, LifecycleConfiguration={"Rules": [
            {"ID": "athena-results-3d", "Status": "Enabled", "Filter": {"Prefix": "athena-results/"},
             "Expiration": {"Days": 3}},
            {"ID": "everything-30d", "Status": "Enabled", "Filter": {"Prefix": ""}, "Expiration": {"Days": 30},
             "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 1}},
        ]})
        s3.put_bucket_tagging(Bucket=self.bucket, Tagging={"TagSet": [{"Key": k, "Value": v} for k, v in TAGS.items()]})
        s3.upload_file(str(ROOT / "aws/glue/foodrun_silver_job.py"), self.bucket, "code/foodrun_silver_job.py")

        glue = self.c("glue")
        for db in GLUE_DBS:
            try:
                glue.create_database(DatabaseInput={"Name": db, "Description": "FoodRun lab"})
            except glue.exceptions.AlreadyExistsException:
                pass

        glue_role = self._role(GLUE_ROLE, "glue.amazonaws.com", self._glue_policy())
        sfn_role = self._role(SFN_ROLE, "states.amazonaws.com", self._sfn_policy())

        try:
            glue.create_job(
                Name=GLUE_JOB, Role=glue_role, GlueVersion="5.1", WorkerType="G.1X", NumberOfWorkers=2,
                ExecutionClass="FLEX", Timeout=15, MaxRetries=0,
                Command={"Name": "glueetl", "PythonVersion": "3", "ScriptLocation": f"s3://{self.bucket}/code/foodrun_silver_job.py"},
                DefaultArguments={"--job-bookmark-option": "job-bookmark-disable", "--enable-metrics": "true"},
                Tags=TAGS,
            )
        except glue.exceptions.AlreadyExistsException:
            pass

        athena = self.c("athena")
        try:
            athena.create_work_group(
                Name=WORKGROUP,
                Configuration={
                    "ResultConfiguration": {"OutputLocation": f"s3://{self.bucket}/athena-results/"},
                    "EnforceWorkGroupConfiguration": True,
                    "PublishCloudWatchMetricsEnabled": True,
                    "BytesScannedCutoffPerQuery": 1_000_000_000,  # 1 GB: a runaway query is cancelled, not billed
                    "EngineVersion": {"SelectedEngineVersion": "Athena engine version 3"},
                },
                Tags=[{"Key": k, "Value": v} for k, v in TAGS.items()],
            )
        except ClientError as e:
            if "already" not in str(e).lower():
                raise

        asl = (ROOT / "aws/stepfunctions/pipeline.asl.json").read_text()
        asl = asl.replace("${GlueJobName}", GLUE_JOB).replace("${WorkGroup}", WORKGROUP).replace("${Bucket}", self.bucket)
        sfn = self.c("stepfunctions")
        if not self._state_machine_arn():
            sfn.create_state_machine(name=STATE_MACHINE, definition=asl, roleArn=sfn_role, type="STANDARD",
                                     tags=[{"key": k, "value": v} for k, v in TAGS.items()])
        print(f"deployed into {self.region}: s3://{self.bucket}, {len(GLUE_DBS)} Glue databases, job {GLUE_JOB}, "
              f"workgroup {WORKGROUP}, state machine {STATE_MACHINE}")

    def _role(self, name: str, service: str, policy: dict) -> str:
        iam = self.c("iam")
        trust = {"Version": "2012-10-17", "Statement": [
            {"Effect": "Allow", "Principal": {"Service": service}, "Action": "sts:AssumeRole"}]}
        try:
            arn = iam.create_role(RoleName=name, AssumeRolePolicyDocument=json.dumps(trust),
                                  Tags=[{"Key": k, "Value": v} for k, v in TAGS.items()])["Role"]["Arn"]
        except iam.exceptions.EntityAlreadyExistsException:
            arn = iam.get_role(RoleName=name)["Role"]["Arn"]
        iam.put_role_policy(RoleName=name, PolicyName=f"{name}-inline", PolicyDocument=json.dumps(policy))
        return arn

    def _glue_policy(self) -> dict:
        b = f"arn:aws:s3:::{self.bucket}"
        return {"Version": "2012-10-17", "Statement": [
            {"Sid": "ReadRawAndCode", "Effect": "Allow", "Action": ["s3:GetObject"],
             "Resource": [f"{b}/raw/*", f"{b}/code/*"]},
            {"Sid": "WriteSilver", "Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
             "Resource": [f"{b}/silver/*", f"{b}/rejects/*", f"{b}/tmp/*"]},
            {"Sid": "List", "Effect": "Allow", "Action": ["s3:ListBucket"], "Resource": [b]},
            {"Sid": "Logs", "Effect": "Allow", "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
             "Resource": [f"arn:aws:logs:{self.region}:{self.account}:log-group:/aws-glue/*"]},
            {"Sid": "Metrics", "Effect": "Allow", "Action": ["cloudwatch:PutMetricData"], "Resource": ["*"],
             "Condition": {"StringEquals": {"cloudwatch:namespace": "Glue"}}},
        ]}

    def _sfn_policy(self) -> dict:
        b = f"arn:aws:s3:::{self.bucket}"
        acct = f"{self.region}:{self.account}"
        return {"Version": "2012-10-17", "Statement": [
            {"Sid": "RunGlue", "Effect": "Allow", "Action": ["glue:StartJobRun", "glue:GetJobRun", "glue:BatchStopJobRun"],
             "Resource": [f"arn:aws:glue:{acct}:job/{GLUE_JOB}"]},
            {"Sid": "RunAthena", "Effect": "Allow",
             "Action": ["athena:StartQueryExecution", "athena:GetQueryExecution", "athena:GetQueryResults", "athena:StopQueryExecution"],
             "Resource": [f"arn:aws:athena:{acct}:workgroup/{WORKGROUP}"]},
            {"Sid": "Catalog", "Effect": "Allow",
             "Action": ["glue:GetDatabase", "glue:GetTable", "glue:GetPartitions", "glue:UpdateTable"],
             "Resource": [f"arn:aws:glue:{acct}:catalog"] + [f"arn:aws:glue:{acct}:database/{d}" for d in GLUE_DBS]
                         + [f"arn:aws:glue:{acct}:table/{d}/*" for d in GLUE_DBS]},
            {"Sid": "AthenaData", "Effect": "Allow",
             "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket", "s3:GetBucketLocation"],
             "Resource": [b, f"{b}/*"]},
        ]}

    # ---------- data + run ----------
    def upload(self, data: Path = ROOT / "data") -> int:
        s3 = self.c("s3")
        n = 0
        for f in sorted((data / "raw").rglob("*")):
            if f.is_file():
                s3.upload_file(str(f), self.bucket, f"raw/{f.relative_to(data / 'raw').as_posix()}")
                n += 1
        print(f"uploaded {n} files to s3://{self.bucket}/raw/")
        return n

    def athena(self, sql: str, wait: bool = True) -> str:
        a = self.c("athena")
        qid = a.start_query_execution(QueryString=sql.replace("${BUCKET}", self.bucket), WorkGroup=WORKGROUP)["QueryExecutionId"]
        while wait:
            st = a.get_query_execution(QueryExecutionId=qid)["QueryExecution"]["Status"]
            if st["State"] in ("SUCCEEDED", "FAILED", "CANCELLED"):
                if st["State"] != "SUCCEEDED":
                    raise RuntimeError(f"Athena {st['State']}: {st.get('StateChangeReason', '')}")
                break
            time.sleep(2)
        return qid

    def tables(self) -> None:
        text = (ROOT / "aws/athena/01_raw_tables.sql").read_text()
        stmts = [s.strip() for s in text.split(";") if s.strip() and not all(
            ln.strip().startswith("--") or not ln.strip() for ln in s.splitlines())]
        for s in stmts:
            self.athena(s)
        print(f"ran {len(stmts)} Athena DDL statements")

    def _state_machine_arn(self) -> str | None:
        for sm in self.c("stepfunctions").list_state_machines()["stateMachines"]:
            if sm["name"] == STATE_MACHINE:
                return sm["stateMachineArn"]
        return None

    def run(self, wait: bool = True) -> str:
        sfn = self.c("stepfunctions")
        arn = sfn.start_execution(stateMachineArn=self._state_machine_arn())["executionArn"]
        print(f"started {arn}")
        while wait:
            st = sfn.describe_execution(executionArn=arn)["status"]
            if st != "RUNNING":
                print(f"execution {st}")
                break
            time.sleep(15)
        return arn

    def verify(self) -> bool:
        sys.path.insert(0, str(ROOT))
        from common.reference import build_reference, connect
        want = build_reference(connect())["gold.daily_city"]
        a = self.c("athena")
        qid = self.athena("SELECT order_date, city, orders, delivered, revenue, avg_delivery_min FROM foodrun_gold.daily_city")
        rows = []
        for page in a.get_paginator("get_query_results").paginate(QueryExecutionId=qid):
            rows += [[d.get("VarCharValue") for d in r["Data"]] for r in page["ResultSet"]["Rows"]]
        got = {(r[0], r[1]): (int(r[2]), int(r[3]), float(r[4])) for r in rows[1:]}
        bad = [k for k, w in zip(zip(want.order_date.astype(str), want.city), want.itertuples())
               if k not in got or got[k][0] != w.orders or abs(got[k][2] - float(w.revenue)) > 0.01]
        print(f"gold.daily_city: {len(got)} rows in Athena, {len(want)} expected, {len(bad)} mismatches")
        return not bad and len(got) == len(want)

    # ---------- audit + teardown ----------
    def audit(self) -> list[str]:
        left = []
        s3 = self.c("s3")
        left += [f"s3 bucket {b['Name']}" for b in s3.list_buckets()["Buckets"] if b["Name"].startswith("foodrun-lab-")]
        glue = self.c("glue")
        left += [f"glue database {d['Name']}" for d in glue.get_databases()["DatabaseList"] if d["Name"].startswith("foodrun_")]
        left += [f"glue job {j}" for j in glue.list_jobs()["JobNames"] if j.startswith("foodrun")]
        left += [f"athena workgroup {w['Name']}" for w in self.c("athena").list_work_groups()["WorkGroups"]
                 if w["Name"].startswith("foodrun")]
        left += [f"state machine {STATE_MACHINE}"] if self._state_machine_arn() else []
        iam = self.c("iam")
        left += [f"iam role {r['RoleName']}" for r in iam.list_roles()["Roles"] if r["RoleName"].startswith("foodrun-")]
        for item in left:
            print("LEFT:", item)
        print(f"audit: {len(left)} FoodRun resources in {self.region}")
        return left

    def teardown(self, keep_budget: bool = True) -> None:
        sfn = self.c("stepfunctions")
        arn = self._state_machine_arn()
        if arn:
            for ex in sfn.list_executions(stateMachineArn=arn, statusFilter="RUNNING")["executions"]:
                sfn.stop_execution(executionArn=ex["executionArn"], cause="teardown")
            sfn.delete_state_machine(stateMachineArn=arn)
        glue = self.c("glue")
        for j in glue.list_jobs()["JobNames"]:
            if j.startswith("foodrun"):
                glue.delete_job(JobName=j)
        for d in GLUE_DBS:
            try:
                glue.delete_database(Name=d)  # also drops its tables
            except glue.exceptions.EntityNotFoundException:
                pass
        try:
            self.c("athena").delete_work_group(WorkGroup=WORKGROUP, RecursiveDeleteOption=True)
        except ClientError:
            pass
        iam = self.c("iam")
        for r in (GLUE_ROLE, SFN_ROLE):
            try:
                for p in iam.list_role_policies(RoleName=r)["PolicyNames"]:
                    iam.delete_role_policy(RoleName=r, PolicyName=p)
                iam.delete_role(RoleName=r)
            except iam.exceptions.NoSuchEntityException:
                pass
        s3 = self.s.resource("s3")
        b = s3.Bucket(self.bucket)
        try:
            b.object_versions.delete()
            b.objects.all().delete()
            b.delete()
        except ClientError as e:
            if e.response["Error"]["Code"] != "NoSuchBucket":
                raise
        if not keep_budget:
            try:
                self.c("budgets").delete_budget(AccountId=self.account, BudgetName=BUDGET)
            except ClientError:
                pass
        print("teardown done (the budget is kept on purpose: it costs nothing and keeps watching)")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["budget", "deploy", "upload", "tables", "run", "verify", "audit", "teardown"])
    ap.add_argument("--limit", type=float, default=5.0, help="budget in USD per month")
    a = ap.parse_args(argv)
    lab = Lab()
    if a.cmd == "budget":
        lab.budget(a.limit)
    elif a.cmd == "verify":
        return 0 if lab.verify() else 1
    elif a.cmd == "audit":
        return 1 if lab.audit() else 0
    elif a.cmd == "teardown":
        lab.teardown()
        return 1 if lab.audit() else 0
    else:
        getattr(lab, a.cmd)()
    return 0


if __name__ == "__main__":
    sys.exit(main())
