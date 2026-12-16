"""Static checks for AI-generated SQL and PySpark. Not a replacement for review: a first filter.

BLOCK = must fix before merge. WARN = a person must look and justify.
"""
from __future__ import annotations

import ast
import re

import sqlglot
from sqlglot import exp

SECRET_NAME = re.compile(r"(password|passwd|secret|token|api_key|access_key)", re.I)
AWS_KEY = re.compile(r"AKIA[0-9A-Z]{16}")


def review_sql(sql: str) -> list[tuple[str, str, str]]:
    findings = []
    for tree in sqlglot.parse(sql, read="duckdb"):
        if tree is None:
            continue
        if isinstance(tree, (exp.Delete, exp.Update)) and not tree.args.get("where"):
            findings.append(("BLOCK", "S1", f"{tree.key.upper()} without WHERE touches every row"))
        if isinstance(tree, (exp.Drop, exp.TruncateTable)):
            findings.append(("BLOCK", "S2", "DROP/TRUNCATE in generated code"))
        for sel in tree.find_all(exp.Select):
            if any(isinstance(e, exp.Star) for e in sel.expressions) and sel is tree:
                findings.append(("WARN", "S3", "SELECT * in a final query: schema changes break consumers"))
            frm = sel.args.get("from_") or sel.args.get("from")
            joins = sel.args.get("joins") or []
            comma = [j for j in joins if not j.args.get("on") and not j.args.get("using") and not j.args.get("kind")]
            if comma or any(j.args.get("kind") == "CROSS" for j in joins):
                where = sel.args.get("where")
                linked = where and any(isinstance(eq.left, exp.Column) and isinstance(eq.right, exp.Column)
                                       and eq.left.table != eq.right.table for eq in where.find_all(exp.EQ))
                if frm is not None and not linked:
                    findings.append(("BLOCK", "S4", "join without a join condition (cartesian product)"))
            where = sel.args.get("where")
            if where:
                for node in where.find_all(exp.Not):
                    if isinstance(node.this, exp.In) and node.this.args.get("query"):
                        findings.append(("WARN", "S5", "NOT IN (subquery) returns nothing if the subquery has a NULL;"
                                                       " use NOT EXISTS"))
                for cmp in where.find_all(exp.EQ, exp.GT, exp.GTE, exp.LT, exp.LTE):
                    if isinstance(cmp.left, (exp.Cast, exp.Func)) and cmp.left.find(exp.Column):
                        col = cmp.left.find(exp.Column).name
                        findings.append(("WARN", "S6", f"function on filter column '{col}' can block partition pruning;"
                                                       " compare the raw column to a range"))
    return findings


def review_python(src: str) -> list[tuple[str, str, str]]:
    findings = []
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            for t in node.targets:
                if isinstance(t, ast.Name) and SECRET_NAME.search(t.id):
                    findings.append(("BLOCK", "P1", f"hard-coded secret in '{t.id}' (line {node.lineno})"))
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and AWS_KEY.search(node.value):
            findings.append(("BLOCK", "P1", f"AWS access key literal (line {node.lineno})"))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"}:
            findings.append(("BLOCK", "P2", f"{node.func.id}() on line {node.lineno}"))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            a, ln = node.func.attr, node.lineno
            if a == "collect":
                findings.append(("WARN", "P3", f".collect() pulls the whole dataset to the driver (line {ln})"))
            if a == "toPandas":
                findings.append(("WARN", "P4", f".toPandas() on an unbounded DataFrame (line {ln})"))
            if a == "crossJoin":
                findings.append(("BLOCK", "P5", f"crossJoin (line {ln})"))
            if a == "option" and len(node.args) == 2 and isinstance(node.args[0], ast.Constant) \
                    and node.args[0].value == "inferSchema":
                findings.append(("WARN", "P6", f"inferSchema on raw data: types drift between runs (line {ln})"))
            if a == "mode" and node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == "overwrite" \
                    and "partitionOverwriteMode" not in src:
                findings.append(("WARN", "P7", f"overwrite without dynamic partition overwrite deletes other partitions"
                                               f" (line {ln})"))
        if isinstance(node, ast.FunctionDef):
            for d in node.decorator_list:
                name = d.func.id if isinstance(d, ast.Call) and isinstance(d.func, ast.Name) else getattr(d, "id", "")
                if name in {"udf", "pandas_udf"}:
                    body = ast.unparse(node)
                    hint = " (F.upper exists)" if ".upper()" in body else ""
                    findings.append(("WARN", "P8", f"Python UDF '{node.name}' is slower than built-ins{hint}"))
    return findings


def review_file(name: str, text: str) -> list[tuple[str, str, str]]:
    return review_sql(text) if name.endswith(".sql") else review_python(text)
