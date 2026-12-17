"""Runnable checks for Chapter 17 exercise solutions (4, 5, 13, 14, 15, 16, 18, 19, 22).
Works on a COPY of the dbt project in work/sol_project and its own DuckDB, so the real project is untouched.
Run: python solutions/solutions.py   (about a minute)"""
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from common import ENV  # noqa: E402

W = HERE / "work"
P, DB = W / "sol_project", W / "sol.duckdb"
DBT = str(Path(sys.executable).parent / "dbt")
env = dict(ENV, FOODRUN_DUCKDB=str(DB), FOODRUN_CI_DUCKDB=str(W / "sol_ci.duckdb"))


def fresh_project():
    shutil.rmtree(P, ignore_errors=True)
    shutil.copytree(HERE / "foodrun_dbt", P, ignore=shutil.ignore_patterns("target", "logs"))
    for f in (DB, Path(str(DB) + ".wal")):
        f.unlink(missing_ok=True)
    subprocess.run([sys.executable, str(HERE / "ingest.py"), "day1"], env=env, check=True, capture_output=True)


def dbt(*args, ok=True):
    r = subprocess.run([DBT, *args, "--project-dir", str(P), "--profiles-dir", str(HERE / "foodrun_dbt")], cwd=P, env=env,
                       capture_output=True, text=True)
    if ok and r.returncode:
        print(r.stdout[-2500:]); raise SystemExit("dbt failed")
    return r.returncode, r.stdout


def q(sql, write=False):
    con = duckdb.connect(str(DB), read_only=not write)
    try:
        return con.execute(sql).fetchall() if not write else con.execute(sql)
    finally:
        con.close()


def ex4():
    import pyarrow.parquet as pq
    src = W / "pruning" / "clustered.parquet"
    if not src.exists():
        print("  run lab 01 first"); return
    t = pq.read_table(src)
    out = W / "pruning" / "clustered_10k.parquet"
    pq.write_table(t, out, row_group_size=10_000)
    from datetime import date
    md = pq.ParquetFile(out).metadata
    names = [md.schema.column(i).name for i in range(md.num_columns)]
    hit = by = 0
    for g in range(md.num_row_groups):
        rg = md.row_group(g)
        st = {names[c]: rg.column(c).statistics for c in range(md.num_columns)}
        if st["order_date"].min <= date(2026, 3, 15) <= st["order_date"].max and st["city"].min <= "Pune" <= st["city"].max:
            hit += 1
            by += sum(rg.column(names.index(c)).total_compressed_size for c in ["amount", "order_date", "city"])
    print(f"  date+city filter, 10k-row groups: {hit} / {md.num_row_groups} groups, {by / 1e6:.2f} MB "
          f"(vs 1 / 24 groups, 0.5 MB with 50k rows); file size {out.stat().st_size / 1e6:.1f} MB vs {src.stat().st_size / 1e6:.1f} MB")


def ex5():
    per_query = 2.0 * (7 / 700 / 8) * 6.25        # TiB per query * USD/TiB
    slots = 100 * 24 * 0.06 * 30
    print(f"  on-demand cost per dashboard query: USD {per_query:.5f}; slots: USD {slots:,.0f}/month")
    print(f"  break-even: {slots / (per_query * 30):,.0f} queries/day")


def ex13_14():
    fresh_project()
    dbt("build")
    f = P / "models" / "marts" / "fct_orders.sql"
    # late row: ordered and updated BEFORE the current max(updated_at), loaded now
    q("insert into raw.orders values (777777, 1, 1, '2026-03-02 10:00', 50000, 'delivered', 'upi', '2026-03-02 10:40', '2026-03-06 01:00')", write=True)
    dbt("run", "--select", "fct_orders")
    print("  current filter, late order loaded?", bool(q("select 1 from marts.fct_orders where order_id = 777777")))
    f.write_text(f.read_text().replace("where updated_at > (select coalesce(max(updated_at), '1900-01-01') from {{ this }})",
                                       "where updated_at > (select coalesce(max(updated_at), '1900-01-01') - interval 3 day from {{ this }})"))
    dbt("run", "--select", "fct_orders")
    print("  3-day lookback, late order loaded?", bool(q("select 1 from marts.fct_orders where order_id = 777777")),
          "| duplicates:", q("select count(*) - count(distinct order_id) from marts.fct_orders")[0][0])
    # ex14: on_schema_change ignore -> new column silently missing
    f.write_text(f.read_text().replace("on_schema_change='append_new_columns'", "on_schema_change='ignore'")
                 .replace("restaurant_name, restaurant_city", "restaurant_name, restaurant_city, 1 as new_col,"))
    f.write_text(f.read_text().replace("1 as new_col,, ", "1 as new_col, "))
    dbt("run", "--select", "fct_orders")
    cols = [r[0] for r in q("select column_name from information_schema.columns where table_name = 'fct_orders'")]
    print("  ex14 ignore: new_col in table?", "new_col" in cols, "(run succeeded, column silently not added)")


def ex15_16_19():
    fresh_project()
    (P / "tests" / "generic" / "not_in_future.sql").write_text(
        "{% test not_in_future(model, column_name) %}\nselect * from {{ model }} where {{ column_name }} > current_timestamp\n{% endtest %}\n")
    y = P / "models" / "staging" / "_staging.yml"
    y.write_text(y.read_text().replace("      - name: status\n", "      - name: ordered_at\n        data_tests: [not_in_future]\n      - name: status\n", 1))
    (P / "tests" / "assert_no_customer_over_50_orders_a_day.sql").write_text(
        "select customer_id, order_date, count(*) as n from {{ ref('stg_orders') }} group by 1, 2 having count(*) > 50\n")
    (P / "macros" / "limit_in_dev.sql").write_text(
        "{% macro limit_in_dev(n) -%}{% if target.name == 'dev' %}limit {{ n }}{% endif %}{%- endmacro %}\n")
    rc, out = dbt("build")
    print("  ex15/16:", [l.split(" ", 3)[-1][:60] for l in out.splitlines() if "not_in_future" in l and "PASS" in l][:1],
          [l.split(" ", 3)[-1][:60] for l in out.splitlines() if "over_50" in l and "PASS" in l][:1])
    rc, out = dbt("compile", "--inline", "select * from {{ ref('stg_orders') }} {{ limit_in_dev(10) }}")
    print("  ex19 dev :", out.strip().splitlines()[-1].strip())
    rc, out = dbt("compile", "--inline", "select * from {{ ref('stg_orders') }} {{ limit_in_dev(10) }}", "--target", "ci")
    print("  ex19 ci  :", out.strip().splitlines()[-1].strip())


def ex18():
    fresh_project()
    (P / "snapshots" / "restaurants_snapshot.yml").write_text("""snapshots:
  - name: restaurants_snapshot
    relation: source('foodrun_app', 'restaurants')
    config:
      unique_key: id
      strategy: check
      check_cols: ['city', 'cuisine']
""")
    dbt("snapshot")
    subprocess.run([sys.executable, str(HERE / "ingest.py"), "day2"], env=env, check=True, capture_output=True)
    dbt("snapshot")
    for r in q("select id, city, dbt_valid_from, dbt_valid_to from snapshots.restaurants_snapshot where id = 5 order by dbt_valid_from"):
        print("  ex18 check strategy:", r)


def ex22():
    fresh_project()
    dbt("build")
    st = W / "sol_state"; shutil.rmtree(st, ignore_errors=True); st.mkdir()
    shutil.copy(P / "target" / "manifest.json", st / "manifest.json")
    f = P / "models" / "staging" / "stg_orders.sql"
    f.write_text(f.read_text().replace("payment_method,", "lower(payment_method) as payment_method,"))
    rc, out = dbt("ls", "--select", "state:modified+", "--state", str(st), "--resource-type", "model", "--output", "name", "--quiet")
    print("  ex22 models selected:", sorted(l.strip() for l in out.splitlines() if l.strip()))


for name, fn in [("ex4", ex4), ("ex5", ex5), ("ex13 + ex14", ex13_14), ("ex15 + ex16 + ex19", ex15_16_19), ("ex18", ex18), ("ex22", ex22)]:
    print(f"== {name}")
    fn()
