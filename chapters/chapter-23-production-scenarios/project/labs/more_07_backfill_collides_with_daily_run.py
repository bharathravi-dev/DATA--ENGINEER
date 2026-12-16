"""Scenario: a backfill rewrote 1 Dec while the daily job was appending late orders for 1 Dec.
The late orders vanished. Reproduce with plain Parquet (silent loss) and Delta (conflict detected)."""
import os
import shutil
import tempfile

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from deltalake import DeltaTable, write_deltalake
from deltalake.exceptions import CommitFailedError

tmp = tempfile.mkdtemp()
day1 = pd.DataFrame({"order_id": range(1000), "d": "2026-12-01", "amount": 100.0})
late = pd.DataFrame({"order_id": range(1000, 1040), "d": "2026-12-01", "amount": 100.0})

print("== Plain Parquet directory ==")
part = os.path.join(tmp, "pq", "d=2026-12-01")
os.makedirs(part)
pq.write_table(pa.Table.from_pandas(day1), os.path.join(part, "a.parquet"))
snapshot = pq.read_table(part).to_pandas()                                   # backfill reads the day (t0)
pq.write_table(pa.Table.from_pandas(late), os.path.join(part, "late.parquet"))   # daily job appends late orders (t1)
fixed = snapshot.assign(amount=snapshot.amount * 1.18)                        # backfill recomputes with tax
shutil.rmtree(part)                                                           # ... and overwrites the folder (t2)
os.makedirs(part)
pq.write_table(pa.Table.from_pandas(fixed), os.path.join(part, "a.parquet"))
print(f"rows for 1 Dec: {pq.read_table(part).num_rows} (expected {len(day1) + len(late)}): 40 late orders silently lost")

print("\n== Delta table (optimistic concurrency) ==")
path = os.path.join(tmp, "delta")
write_deltalake(path, pa.Table.from_pandas(day1), partition_by=["d"])
stale = DeltaTable(path)                                                       # backfill starts at version 0
write_deltalake(path, pa.Table.from_pandas(late), mode="append")               # daily job commits version 1
try:
    snap = stale.to_pyarrow_table(engine="datafusion").to_pandas()
    write_deltalake(stale, pa.Table.from_pandas(snap.assign(amount=snap.amount * 1.18)),
                    mode="overwrite", predicate="d = '2026-12-01'")
except CommitFailedError as e:
    print("backfill commit rejected:", str(e).splitlines()[0])
fresh = DeltaTable(path)                                                       # retry from the latest version
snap = fresh.to_pyarrow_table(engine="datafusion").to_pandas()
write_deltalake(fresh, pa.Table.from_pandas(snap.assign(amount=snap.amount * 1.18)), mode="overwrite",
                predicate="d = '2026-12-01'")
print(f"after retry: {DeltaTable(path).to_pyarrow_table(engine='datafusion').num_rows} rows for 1 Dec (late orders kept)")
print("\nPrevent: one writer per partition at a time (orchestrator pools/locks), backfills that skip dates the"
      " daily job owns, table formats with conflict detection, and row-count checks after backfills.")
shutil.rmtree(tmp)
