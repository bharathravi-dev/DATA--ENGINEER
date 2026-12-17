"""Lab 02: Great Expectations (GX Core 1.x): an expectation suite for one day's orders, validated on three days."""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("GX_ANALYTICS_ENABLED", "False")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import great_expectations as gx  # noqa: E402
import great_expectations.expectations as gxe  # noqa: E402

from common import HERE, orders_df, title  # noqa: E402

title("1. context, data source, asset, batch definition")
ctx = gx.get_context(mode="ephemeral")          # file mode (gx/ folder in git) or GX Cloud in real projects
source = ctx.data_sources.add_pandas("foodrun")
asset = source.add_dataframe_asset("orders_daily")
batch_def = asset.add_batch_definition_whole_dataframe("one_day")
print("  data source 'foodrun' (pandas) -> asset 'orders_daily' -> batch definition 'one_day'")
print("  With Spark or SQL: add_spark / add_postgres / add_databricks_sql, and batch by a date column.")

title("2. the expectation suite")
suite = ctx.suites.add(gx.ExpectationSuite(name="orders_daily"))
for e in [
    gxe.ExpectTableColumnsToMatchOrderedList(column_list=[
        "order_id", "customer_id", "restaurant_id", "city", "amount", "status", "ordered_at", "delivered_at"]),
    gxe.ExpectTableRowCountToBeBetween(min_value=800, max_value=2500),
    gxe.ExpectColumnValuesToNotBeNull(column="order_id"),
    gxe.ExpectColumnValuesToBeUnique(column="order_id"),
    gxe.ExpectColumnValuesToNotBeNull(column="city", mostly=0.99),        # tolerate up to 1% missing
    gxe.ExpectColumnValuesToBeBetween(column="amount", min_value=0.01, max_value=20000),
    gxe.ExpectColumnValuesToBeInSet(column="status", value_set=["delivered", "cancelled", "refunded"]),
    gxe.ExpectColumnPairValuesAToBeGreaterThanB(column_A="delivered_at", column_B="ordered_at", or_equal=True,
                                                ignore_row_if="either_value_is_missing", mostly=0.99),
]:
    suite.add_expectation(e)
(HERE / "checks").mkdir(exist_ok=True)
(HERE / "checks" / "gx_orders_daily_suite.json").write_text(json.dumps(suite.to_json_dict(), indent=2, default=str))
print(f"  {len(suite.expectations)} expectations, saved to checks/gx_orders_daily_suite.json")

vd = ctx.validation_definitions.add(gx.ValidationDefinition(name="orders_daily_vd", data=batch_def, suite=suite))

title("3. validate four days")
for d in ["2026-03-02", "2026-03-03", "2026-03-04", "2026-03-06"]:
    res = vd.run(batch_parameters={"dataframe": orders_df(d)})
    stats = res.statistics
    print(f"\n  {d}: success={res.success}  {stats['successful_expectations']}/{stats['evaluated_expectations']} passed")
    for r in res.results:
        if not r.success:
            cfg = r.expectation_config
            col = cfg.kwargs.get("column", cfg.kwargs.get("column_A", ""))
            info = r.result
            detail = (f"unexpected {info.get('unexpected_count')} ({info.get('unexpected_percent', 0):.2f}%), "
                      f"sample {info.get('partial_unexpected_list', [])[:3]}") if "unexpected_count" in info \
                else f"observed {info.get('observed_value')}"
            print(f"    FAIL {cfg.type} {col}: {detail}")

title("4. checkpoint: validation + actions (what runs in a pipeline)")
cp = ctx.checkpoints.add(gx.Checkpoint(name="orders_daily_cp", validation_definitions=[vd],
                                       result_format={"result_format": "SUMMARY"}))
r = cp.run(batch_parameters={"dataframe": orders_df("2026-03-02")})
print(f"  checkpoint on 2026-03-02: success={r.success}")
print("  Actions you'd add: UpdateDataDocsAction (HTML report), SlackNotificationAction, or your own.")
print("  In the pipeline: if not result.success -> stop the load or quarantine the batch (lab 04).")
