"""Scenario: a deploy at 10:00 wrote wrong amounts (paise treated as rupees) into a Delta table; dashboards
are wrong. Roll the table back with time travel, then re-run correct code for the affected window."""
import shutil
import tempfile

import pandas as pd
import pyarrow as pa
from deltalake import DeltaTable, write_deltalake

tmp = tempfile.mkdtemp()
path = f"{tmp}/gold_orders"
good = pd.DataFrame({"order_id": range(100), "amount_inr": 450.0})
write_deltalake(path, pa.Table.from_pandas(good))                                      # v0 yesterday
write_deltalake(path, pa.Table.from_pandas(good.assign(order_id=good.order_id + 100)), mode="append")   # v1 09:00 run
bad = good.assign(order_id=good.order_id + 200, amount_inr=45000.0)                    # v2 10:00 buggy deploy (x100)
write_deltalake(path, pa.Table.from_pandas(bad), mode="append")
total = lambda: DeltaTable(path).to_pyarrow_table(engine="datafusion").to_pandas().amount_inr.sum()   # noqa: E731
print("history:", [(h["version"], h["operation"]) for h in sorted(DeltaTable(path).history(), key=lambda h: h["version"])])
print(f"total now (wrong): {total():,.0f}")
DeltaTable(path).restore(1)                                                            # back to the 09:00 state
print(f"after RESTORE to version 1: {total():,.0f}")
write_deltalake(path, pa.Table.from_pandas(bad.assign(amount_inr=450.0)), mode="append")   # re-run with the fix
print(f"after re-running 10:00 with fixed code: {total():,.0f}")
print("History is kept (the restore is a new commit), so the incident is auditable. Downstream tables built"
      " from v2 must be rebuilt too: use lineage to list them.")
shutil.rmtree(tmp)
