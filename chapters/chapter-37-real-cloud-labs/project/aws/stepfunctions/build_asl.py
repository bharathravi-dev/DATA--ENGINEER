"""Build the Step Functions state machine (Amazon States Language) for the FoodRun pipeline.

    Glue job (silver) -> Athena DELETE/INSERT (gold, Iceberg) -> row-count gate -> Succeed

Generated from aws/athena/03_gold_refresh.sql so the SQL lives in one place.
Placeholders ${GlueJobName}, ${WorkGroup}, ${Bucket} are filled by Terraform
(templatefile) or by scripts/foodrun_aws.py.

    python aws/stepfunctions/build_asl.py   # rewrites pipeline.asl.json
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SQL = HERE.parent / "athena" / "03_gold_refresh.sql"
OUT = HERE / "pipeline.asl.json"

ATHENA_RETRY = [{
    "ErrorEquals": ["Athena.TooManyRequestsException", "Athena.InternalServerException"],
    "IntervalSeconds": 5, "MaxAttempts": 3, "BackoffRate": 2.0,
}]


def steps(text: str) -> list[tuple[str, str]]:
    out = []
    for name, stmt in re.findall(r"--\s*@step\s+(\w+)\s*\n(.*?);\s*$", text, re.S | re.M):
        stmt = "\n".join(ln for ln in stmt.splitlines() if not ln.strip().startswith("--"))
        out.append((name, " ".join(stmt.split())))
    return out


def athena_state(sql: str, nxt: str, wait: bool = True) -> dict:
    return {
        "Type": "Task",
        "Resource": "arn:aws:states:::athena:startQueryExecution" + (".sync" if wait else ""),
        "Parameters": {
            "QueryString": sql,
            "WorkGroup": "${WorkGroup}",
            "QueryExecutionContext": {"Database": "foodrun_gold"},
        },
        "Retry": ATHENA_RETRY,
        "Catch": [{"ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "PipelineFailed"}],
        "ResultPath": "$.athena",
        "Next": nxt,
    }


def build() -> dict:
    sql_steps = steps(SQL.read_text())
    states: dict = {
        "RunGlueSilver": {
            "Type": "Task",
            "Comment": "raw JSON -> silver Parquet. .sync waits for the job to finish.",
            "Resource": "arn:aws:states:::glue:startJobRun.sync",
            "Parameters": {
                "JobName": "${GlueJobName}",
                "Arguments": {
                    "--RAW_PATH": "s3://${Bucket}/raw",
                    "--SILVER_PATH": "s3://${Bucket}/silver/orders",
                    "--REJECT_PATH": "s3://${Bucket}/rejects/orders",
                    "--RUN_DATE.$": "$$.Execution.StartTime",
                },
            },
            "TimeoutSeconds": 1200,
            "Retry": [{"ErrorEquals": ["Glue.ConcurrentRunsExceededException"], "IntervalSeconds": 60,
                       "MaxAttempts": 3, "BackoffRate": 2.0}],
            "Catch": [{"ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "PipelineFailed"}],
            "ResultPath": "$.glue",
            "Next": sql_steps[0][0],
        }
    }
    for i, (name, sql) in enumerate(sql_steps):
        nxt = sql_steps[i + 1][0] if i + 1 < len(sql_steps) else "GetRowCount"
        states[name] = athena_state(sql, nxt)
    states["GetRowCount"] = {
        "Type": "Task",
        "Resource": "arn:aws:states:::athena:getQueryResults",
        "Parameters": {"QueryExecutionId.$": "$.athena.QueryExecution.QueryExecutionId"},
        "ResultSelector": {"n.$": "States.StringToJson($.ResultSet.Rows[1].Data[0].VarCharValue)"},
        "ResultPath": "$.gold",
        "Next": "GoldNotEmpty",
    }
    states["GoldNotEmpty"] = {
        "Type": "Choice",
        "Comment": "A job that 'succeeds' but writes zero rows is the most common silent failure.",
        "Choices": [{"Variable": "$.gold.n", "NumericGreaterThan": 0, "Next": "PipelineSucceeded"}],
        "Default": "GoldIsEmpty",
    }
    states["GoldIsEmpty"] = {"Type": "Fail", "Error": "GoldEmpty", "Cause": "gold.daily_city has 0 rows after refresh"}
    states["PipelineFailed"] = {"Type": "Fail", "Error": "PipelineFailed", "Cause": "a step failed; see $.error in the execution history"}
    states["PipelineSucceeded"] = {"Type": "Succeed"}
    return {
        "Comment": "FoodRun daily pipeline: Glue silver -> Athena Iceberg gold -> row-count gate",
        "StartAt": "RunGlueSilver",
        "TimeoutSeconds": 3600,
        "States": states,
    }


if __name__ == "__main__":
    asl = build()
    OUT.write_text(json.dumps(asl, indent=2) + "\n")
    print(f"wrote {OUT.name}: {len(asl['States'])} states")
