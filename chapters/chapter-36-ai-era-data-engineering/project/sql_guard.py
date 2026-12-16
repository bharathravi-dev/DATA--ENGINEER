"""Guardrails for model-written SQL: parse, read-only, allowlist, PII block, schema check, LIMIT."""
from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import OptimizeError, ParseError
from sqlglot.optimizer.qualify import qualify

from foodrun_db import PII_COLUMNS, SCHEMA

WRITE_NODES = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter, exp.Command, exp.Merge,
               exp.TruncateTable)


class GuardError(ValueError):
    pass


def guard(sql: str, max_rows: int = 1000, allowed: set[str] | None = None) -> str:
    allowed = allowed or set(SCHEMA)
    try:
        stmts = [s for s in sqlglot.parse(sql, read="duckdb") if s is not None]
    except ParseError as e:
        raise GuardError(f"cannot parse: {str(e).splitlines()[0]}") from e
    if len(stmts) != 1:
        raise GuardError("exactly one statement allowed")
    tree = stmts[0]
    if any(tree.find_all(*WRITE_NODES)) or not isinstance(tree, (exp.Select, exp.Union, exp.With)):
        raise GuardError("read-only: only SELECT is allowed")
    ctes = {c.alias_or_name for c in tree.find_all(exp.CTE)}
    for t in tree.find_all(exp.Table):
        if t.name not in allowed and t.name not in ctes:
            raise GuardError(f"table '{t.name}' is not on the allowlist")
    try:
        q = qualify(tree.copy(), schema=SCHEMA, dialect="duckdb", validate_qualify_columns=True)
    except OptimizeError as e:
        raise GuardError(f"schema check failed: {e}") from e
    alias_to_table = {t.alias_or_name: t.name for t in q.find_all(exp.Table)}
    for c in q.find_all(exp.Column):
        if (alias_to_table.get(c.table, c.table), c.name) in PII_COLUMNS:
            raise GuardError(f"column '{c.name}' is PII and blocked")
    if isinstance(tree, exp.Select) and not tree.args.get("limit"):
        tree = tree.limit(max_rows)
    elif isinstance(tree, exp.Select):
        n = tree.args["limit"].expression
        if isinstance(n, exp.Literal) and int(n.this) > max_rows:
            tree = tree.limit(max_rows)
    return tree.sql(dialect="duckdb")
