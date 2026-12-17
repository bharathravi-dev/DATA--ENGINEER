"""Lab 07: right to be forgotten in a lakehouse (Delta Lake via delta-rs): DELETE, why time travel still shows
the data, VACUUM, and crypto-shredding as the alternative for copies you can't rewrite."""
import os
import warnings
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pyarrow.compute as pc  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
from deltalake import DeltaTable, write_deltalake  # noqa: E402

import catalog  # noqa: E402
import pii  # noqa: E402
from common import WORK, con, title  # noqa: E402

warnings.filterwarnings("ignore", category=DeprecationWarning)

c = con()
root = WORK / "lab07"
shutil.rmtree(root, ignore_errors=True)
cust_path, orders_path = str(root / "customers"), str(root / "silver_orders")
SUBJECT = 42

title("1. two Delta tables hold the subject's data")
write_deltalake(cust_path, c.sql("SELECT * FROM customers").arrow())
for d in ["2026-03-01", "2026-03-02", "2026-03-03"]:            # one append per day = one version per day
    write_deltalake(orders_path, c.sql(f"SELECT o.*, cu.email FROM orders o JOIN customers cu USING (customer_id) "
                                       f"WHERE order_date = '{d}'").arrow(), mode="append", partition_by=["order_date"])
oc = DeltaTable(orders_path)
n_orders = pc.sum(pc.equal(oc.to_pyarrow_table(columns=["customer_id"])["customer_id"], SUBJECT)).as_py()
print(f"  customers v{DeltaTable(cust_path).version()}: customer {SUBJECT} present; silver_orders v{oc.version()}: {n_orders} orders with email")
print("  Where else? lab 05's lineage says email flows to stg_customers and mart_customer_value; plus raw files,")
print("  Kafka topics, backups, exports, logs. An erasure request is a search across all of them.")

title("2. DELETE the subject")
DeltaTable(cust_path).delete(f"customer_id = {SUBJECT}")
DeltaTable(orders_path).delete(f"customer_id = {SUBJECT}")
for name, path in [("customers", cust_path), ("silver_orders", orders_path)]:
    dt = DeltaTable(path)
    now = pc.sum(pc.equal(dt.to_pyarrow_table(columns=["customer_id"])["customer_id"], SUBJECT)).as_py()
    print(f"  {name}: version {dt.version()}, rows for {SUBJECT} now: {now}")

title("3. but time travel still returns it, and the old files are still on disk")
old = DeltaTable(cust_path, version=0).to_pyarrow_table(filters=[("customer_id", "=", SUBJECT)])
print(f"  customers VERSION AS OF 0 -> {old.num_rows} row, email {old['email'][0]}")
files = list(Path(cust_path).glob("*.parquet"))
holding = [f.name[:18] for f in files if SUBJECT in pq.read_table(f, columns=["customer_id"])["customer_id"].to_pylist()]
print(f"  parquet files in the table folder: {len(files)}; files still containing customer {SUBJECT}: {holding}")

title("4. VACUUM removes files no longer referenced by the current version")
for path in (cust_path, orders_path):
    removed = DeltaTable(path).vacuum(retention_hours=0, enforce_retention_duration=False, dry_run=False)
    print(f"  vacuum {Path(path).name}: removed {len(removed)} files")
try:
    DeltaTable(cust_path, version=0).to_pyarrow_table()
    print("  version 0 still readable?!")
except Exception as e:
    print(f"  VERSION AS OF 0 now fails: {type(e).__name__}")
left = sum(SUBJECT in pq.read_table(f, columns=["customer_id"])["customer_id"].to_pylist() for f in Path(cust_path).glob("*.parquet"))
print(f"  files still containing customer {SUBJECT}: {left}")
print("""  In production: keep the default 7-day retention (readers and time travel need it) and run VACUUM on a schedule
  so erased data disappears within your documented window (e.g. 30 days). Databricks with deletion vectors
  only marks rows: run REORG TABLE ... APPLY (PURGE) before VACUUM so the files are actually rewritten.""")

title("5. crypto-shredding: encrypt PII with a per-subject key, delete the key to erase every copy")
keys = {cid: os.urandom(32) for cid in range(1, 2001)}            # a key table in KMS / a secured store
sample = c.sql(f"SELECT customer_id, email FROM customers WHERE customer_id IN ({SUBJECT}, 43)").fetchall()
stored = {cid: pii.encrypt_field(email, keys[cid], aad=str(cid).encode()) for cid, email in sample}
print(f"  encrypted email for {SUBJECT} (in tables, Kafka, backups...): {stored[SUBJECT][:28]}...")
del keys[SUBJECT]                                                  # the erasure
for cid, blob in stored.items():
    try:
        print(f"  customer {cid}: {pii.decrypt_field(blob, keys[cid], aad=str(cid).encode())}")
    except KeyError:
        print(f"  customer {cid}: key deleted -> ciphertext is unrecoverable in every copy, including backups")
print("  Cost: every read decrypts (keep a key cache), joins on email need a keyed hash column instead (lab 06).")

title("6. what to keep: erase personal data, keep facts you're obliged to keep")
print("  Tax law may require keeping invoices: keep order_id, amount, date; drop or pseudonymise customer fields.")
pii_cols = sorted(f"{t}.{col}" for t, tb in catalog.build({"raw_customers": c.sql('SELECT * FROM customers LIMIT 200').df().to_dict('list')}).items()
                  for col in tb.tags)
print(f"  catalog-tagged PII columns to cover in the erasure job: {pii_cols}")
