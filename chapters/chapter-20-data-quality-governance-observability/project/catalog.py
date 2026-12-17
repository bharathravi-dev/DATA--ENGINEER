"""A tiny data catalog with column-level lineage: what Unity Catalog, Purview, Glue Data Catalog + DataZone,
DataHub or OpenMetadata do at scale. Lineage is parsed from the SQL models with sqlglot."""
import re
from dataclasses import dataclass, field
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.lineage import lineage

HERE = Path(__file__).resolve().parent
SQL_DIR = HERE / "sql"

# Source tables and their schemas (the raw layer), plus ownership and classification.
SOURCES = {
    "raw_orders": {"order_id": "BIGINT", "customer_id": "BIGINT", "restaurant_id": "BIGINT", "city": "VARCHAR",
                   "amount": "DOUBLE", "status": "VARCHAR", "ordered_at": "TIMESTAMP", "delivered_at": "TIMESTAMP"},
    "raw_customers": {"customer_id": "BIGINT", "name": "VARCHAR", "email": "VARCHAR", "phone": "VARCHAR",
                      "city": "VARCHAR", "signup_date": "DATE"},
}
OWNERS = {"raw_orders": "orders-team", "raw_customers": "crm-team"}
PII_PATTERNS = {"email": r"^[\w.+-]+@[\w-]+\.[\w.]+$", "phone": r"^\+?\d[\d\s-]{8,}$"}
PII_NAME_HINTS = {"name": "PII.name", "email": "PII.email", "phone": "PII.phone"}


@dataclass
class Table:
    name: str
    layer: str
    owner: str
    columns: dict = field(default_factory=dict)          # column -> type
    tags: dict = field(default_factory=dict)             # column -> set of tags
    upstream: dict = field(default_factory=dict)         # column -> set of "table.column"
    sql: str = ""


def classify(values_by_column):
    """Tag columns as PII by name hints and by sampling values (what Purview/Macie/UC classification do)."""
    tags = {}
    for col, values in values_by_column.items():
        t = set()
        if col in PII_NAME_HINTS:
            t.add(PII_NAME_HINTS[col])
        for kind, pat in PII_PATTERNS.items():
            vals = [str(v) for v in values if v is not None][:200]
            if vals and sum(bool(re.match(pat, v)) for v in vals) / len(vals) > 0.9:
                t.add(f"PII.{kind}")
        if t:
            tags[col] = t
    return tags


def build(samples):
    """samples: {source_table: {column: [values]}} for classification. Returns {name: Table} in dependency order."""
    cat = {}
    for name, cols in SOURCES.items():
        cat[name] = Table(name, "raw", OWNERS[name], dict(cols), classify(samples.get(name, {})))
    schema = {n: dict(c) for n, c in SOURCES.items()}
    pending = {p.stem: p.read_text() for p in sorted(SQL_DIR.glob("*.sql"))}
    while pending:                                         # resolve models whose inputs are known
        progressed = False
        for model, sql in list(pending.items()):
            tree = sqlglot.parse_one(sql, read="duckdb")
            inputs = {t.name for t in tree.find_all(exp.Table)}
            if not inputs <= set(cat):
                continue
            t = Table(model, model.split("_")[0], "analytics-team", sql=sql)
            for sel in tree.selects:
                col = sel.alias_or_name
                t.columns[col] = "?"
                node = lineage(col, sql, schema=schema, dialect="duckdb")
                srcs = {f"{leaf.source.name}.{leaf.name.split('.')[-1]}" for leaf in node.walk()
                        if not leaf.downstream and isinstance(leaf.source, exp.Table)}
                t.upstream[col] = srcs
                inherited = set().union(*[cat[s.split(".")[0]].tags.get(s.split(".")[1], set()) for s in srcs]) if srcs else set()
                if inherited:
                    t.tags[col] = inherited                   # tags propagate along lineage
            schema[model] = {c: "VARCHAR" for c in t.columns}
            cat[model] = t
            del pending[model]
            progressed = True
        if not progressed:
            raise ValueError(f"unresolved models: {list(pending)}")
    return cat


def downstream(cat, table_col):
    """All columns that (transitively) derive from table.column: impact analysis."""
    out, frontier = set(), {table_col}
    while frontier:
        nxt = set()
        for t in cat.values():
            for col, ups in t.upstream.items():
                if ups & frontier and f"{t.name}.{col}" not in out:
                    nxt.add(f"{t.name}.{col}")
        out |= nxt
        frontier = nxt
    return out


def upstream(cat, table_col):
    """Root source columns of a column: root-cause analysis."""
    t, col = table_col.split(".")
    if not cat[t].upstream.get(col):
        return {table_col}
    return set().union(*[upstream(cat, u) for u in cat[t].upstream[col]])
