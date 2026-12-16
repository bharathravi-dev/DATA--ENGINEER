"""More designs 06: GDPR / DPDP deletion at scale. Delete customers from a 90-day Delta table:
one request at a time vs weekly batches, then crypto-shredding (delete the key, not the rows)."""
import shutil
import tempfile
import time

import numpy as np
import pandas as pd
import pyarrow as pa
from cryptography.fernet import Fernet
from deltalake import DeltaTable, write_deltalake

rng = np.random.default_rng(22)
tmp = tempfile.mkdtemp()
n = 900_000
df = pd.DataFrame({"order_id": np.arange(n), "customer_id": rng.integers(1, 60_001, n),
                   "order_date": (pd.Timestamp("2026-09-01") + pd.to_timedelta(rng.integers(0, 90, n), unit="D")).astype(str),
                   "amount": rng.uniform(150, 1200, n).round(2)})
requests = rng.choice(np.arange(1, 60_001), 100, replace=False)


def fresh(name):
    path = f"{tmp}/{name}"
    write_deltalake(path, pa.Table.from_pandas(df), partition_by=["order_date"])
    return path


def files_touched(path, since_version):
    dt = DeltaTable(path)
    hist = [h for h in dt.history() if h["version"] > since_version]
    return sum(int(h.get("operationMetrics", {}).get("num_added_files", 0)) for h in hist), len(hist)


print(f"== Table: {n:,} orders, 90 daily partitions; 100 deletion requests ==")
for mode in ("one at a time", "weekly batch"):
    path = fresh(mode.replace(" ", "_"))
    v0 = DeltaTable(path).version()
    t0 = time.perf_counter()
    if mode == "one at a time":
        for c in requests:
            DeltaTable(path).delete(f"customer_id = {int(c)}")
    else:
        DeltaTable(path).delete(f"customer_id IN ({', '.join(str(int(c)) for c in requests)})")
    rewritten, commits = files_touched(path, v0)
    left = DeltaTable(path).to_pyarrow_table(columns=["customer_id"], engine="datafusion").to_pandas().customer_id.isin(requests).sum()
    print(f"{mode:14s}: {commits:3d} commits, {rewritten:4d} files rewritten, {time.perf_counter() - t0:5.1f}s, "
          f"rows left for those customers: {left}")
print("Deleted rows still exist in old files until VACUUM removes files older than the retention period;")
print("the deletion SLA must include VACUUM (and backups, replicas, downstream copies).")

print("\n== Crypto-shredding ==")
keys = {int(c): Fernet.generate_key() for c in df.customer_id.unique()[:2000]}     # key store (KMS in production)
sample = df[df.customer_id.isin(keys)].head(5).copy()
sample["phone_enc"] = [Fernet(keys[int(c)]).encrypt(f"9{c:09d}".encode()) for c in sample.customer_id]
victim = int(sample.customer_id.iloc[0])
del keys[victim]                                                                     # the "delete": drop one key
readable = []
for c, token in zip(sample.customer_id, sample.phone_enc):
    readable.append(Fernet(keys[int(c)]).decrypt(token).decode() if int(c) in keys else "<unreadable>")
print(f"customer {victim}'s key deleted; decrypted phones: {readable}")
print("Rows stay (aggregates and history intact), PII is unrecoverable everywhere the ciphertext was copied.")
shutil.rmtree(tmp)
