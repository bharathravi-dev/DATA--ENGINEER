# 07: Files & Data Formats ⭐

> **Run these examples from the `chapter-02-python/` folder** so the paths `practice-data/...` work.

## What you'll learn
- Opening files safely with `with`; modes, encodings and newlines
- `pathlib`: the modern way to handle paths, list files and build folders
- CSV with the `csv` module (reader, DictReader, DictWriter) and its gotchas
- JSON (`json.load/loads/dump/dumps`), nested JSON, JSON Lines
- Compressed files (gzip), reading huge files line by line or in chunks
- Parquet with pyarrow (a preview of columnar formats)
- File-system utilities: `shutil`, `os`, temporary files, atomic writes

---

## 1. Opening files

```python
>>> with open("practice-data/products.csv", encoding="utf-8") as f:   # `with` closes the file automatically
...     first_line = f.readline()
...
>>> first_line
'product_id,product_name,category,price\n'
>>> f.closed
True
```
**Always use `with`.** It closes the file even if an error happens. (Forgetting to close files leaks resources and can leave writes unflushed.)

| Mode | Meaning |
|---|---|
| `"r"` | Read text (the default) |
| `"w"` | Write text: **overwrites** the file! |
| `"a"` | Append |
| `"x"` | Create; fails if the file exists (a safe "don't overwrite") |
| `"rb"` / `"wb"` | Binary (images, Parquet, gzip bytes) |

### Reading patterns
```python
>>> with open("practice-data/products.csv", encoding="utf-8") as f:
...     content = f.read()                # the whole file as ONE string (small files only)
...
>>> content.count("\n")
5
>>> with open("practice-data/products.csv", encoding="utf-8") as f:
...     lines = f.read().splitlines()     # a list of lines without "\n"
...
>>> lines[1]
'1,Laptop,Electronics,60000'
>>> with open("practice-data/products.csv", encoding="utf-8") as f:
...     for line in f:                    # ✅ line by line: constant memory, works on 100 GB files
...         pass
...
```

### Writing
```python
>>> import os
>>> os.makedirs("output", exist_ok=True)
>>> with open("output/report.txt", "w", encoding="utf-8") as f:
...     f.write("status,count\n")
...     f.writelines(["DELIVERED,9\n", "SHIPPED,1\n"])
...
13
>>> open("output/report.txt", encoding="utf-8").read()
'status,count\nDELIVERED,9\nSHIPPED,1\n'
```
(`f.write` returns the number of characters written, which is why the REPL shows `13`.)

---

## 2. pathlib: paths as objects

```python
>>> from pathlib import Path
>>> data = Path("practice-data")
>>> p = data / "orders.csv"                 # build paths with /; works on Windows and Mac
>>> p.name, p.stem, p.suffix, p.parent.name
('orders.csv', 'orders', '.csv', 'practice-data')
>>> p.exists(), p.is_file(), data.is_dir()
(True, True, True)
>>> sorted(f.name for f in data.glob("api_orders_page*.json"))     # find files by pattern
['api_orders_page1.json', 'api_orders_page2.json', 'api_orders_page3.json']
>>> len(p.read_text(encoding="utf-8").splitlines())                # quick read
13
>>> out = Path("output") / "2026" / "03"
>>> out.mkdir(parents=True, exist_ok=True)                         # create nested folders
>>> (out / "done.flag").write_text("ok", encoding="utf-8")
2
>>> p.stat().st_size > 0                                           # size in bytes
True
```
`Path.rglob("*.csv")` searches recursively. Use pathlib in new code; you'll still see `os.path.join` in older code.

**Data engineering pattern: date-partitioned folders** (the same layout as Hive and Spark):
```python
>>> from datetime import date
>>> d = date(2026, 3, 1)
>>> str(Path("lake/bronze/orders") / f"year={d.year}" / f"month={d.month:02d}" / f"day={d.day:02d}")
'lake/bronze/orders/year=2026/month=03/day=01'
```

---

## 3. ⭐ CSV

CSV looks simple, but it isn't: quoted fields can contain commas, newlines and quotes. **Never parse CSV with `line.split(",")`.** Use the `csv` module.

### csv.reader: rows as lists
```python
>>> import csv
>>> with open("practice-data/orders.csv", newline="", encoding="utf-8") as f:   # newline="" is required for csv
...     reader = csv.reader(f)
...     header = next(reader)            # first row
...     rows = list(reader)
...
>>> header
['order_id', 'customer_id', 'order_date', 'amount', 'status']
>>> rows[0], len(rows)
(['1', '1', '2026-01-05', '60800', 'DELIVERED'], 12)
```
**Everything from a CSV is a string.** You must convert types yourself.

### csv.DictReader: rows as dicts (usually better)
```python
>>> with open("practice-data/orders.csv", newline="", encoding="utf-8") as f:
...     orders = list(csv.DictReader(f))
...
>>> orders[2]
{'order_id': '3', 'customer_id': '1', 'order_date': '2026-02-03', 'amount': '12000', 'status': 'DELIVERED '}
>>> orders[8] == orders[7]                                    # an exact duplicate row (order 8 twice)
True
>>> orders[9]["amount"] == "", orders[11]["amount"]          # empty value; bad value
(True, '12a')
```
Notice the trailing space in `'DELIVERED '`, the empty amount and `'12a'`. This file is deliberately messy, like real data.

### Profiling the file quickly
```python
>>> from collections import Counter
>>> Counter(o["status"].strip().upper() for o in orders)
Counter({'DELIVERED': 9, 'CANCELLED': 1, 'SHIPPED': 1, 'PENDING': 1})
>>> ids = [o["order_id"] for o in orders]
>>> [i for i, n in Counter(ids).items() if n > 1]           # duplicate keys
['8']
```

### csv.DictWriter: writing
```python
>>> clean = [{"order_id": 1, "amount": 60800, "note": 'said "fast", please'},
...          {"order_id": 2, "amount": 800, "note": "line1\nline2"}]
>>> with open("output/clean.csv", "w", newline="", encoding="utf-8") as f:
...     w = csv.DictWriter(f, fieldnames=["order_id", "amount", "note"])
...     _ = w.writeheader()                  # returns the number of characters written; `_ =` hides it in the REPL
...     w.writerows(clean)
...
>>> print(open("output/clean.csv", encoding="utf-8").read())
order_id,amount,note
1,60800,"said ""fast"", please"
2,800,"line1
line2"
<BLANKLINE>
```
The module quoted the comma, the quotes and the newline correctly. `split(",")` would have broken all three.

**Options:** `delimiter="|"` (pipe-separated files), `quotechar`, `csv.DictWriter(..., extrasaction="ignore")` (skip extra keys), `restval=""` (fill missing keys).

---

## 4. ⭐ JSON

| Function | Converts |
|---|---|
| `json.load(f)` | file → Python object |
| `json.loads(s)` | string → Python object |
| `json.dump(obj, f)` | Python object → file |
| `json.dumps(obj)` | Python object → string |

| JSON | Python |
|---|---|
| object `{}` | `dict` |
| array `[]` | `list` |
| string | `str` |
| number | `int` / `float` |
| `true` / `false` | `True` / `False` |
| `null` | `None` |

```python
>>> import json
>>> with open("practice-data/customers.json", encoding="utf-8") as f:
...     customers = json.load(f)
...
>>> len(customers), customers[0]["address"]["city"]
(5, 'Bangalore')
>>> [c["address"].get("pincode") for c in customers]          # missing key vs null: both become None with .get
['560001', '400001', None, None, '411001']
>>> [c.get("tags", []) for c in customers][-1]                 # Farhan has no "tags" key
[]
>>> record = {"order_id": 1, "amount": 60800, "delivered": True, "coupon": None}
>>> json.dumps(record)
'{"order_id": 1, "amount": 60800, "delivered": true, "coupon": null}'
>>> print(json.dumps({"b": 1, "a": [1, 2]}, indent=2, sort_keys=True))     # pretty printing
{
  "a": [
    1,
    2
  ],
  "b": 1
}
>>> json.loads('{"price": 12.5, "tags": ["new"]}')["tags"]
['new']
```
**Types JSON can't handle** (dates, Decimal, sets) need converting:
```python
>>> from datetime import date
>>> json.dumps({"d": date(2026, 3, 1)})
Traceback (most recent call last):
  ...
TypeError: Object of type date is not JSON serializable
>>> json.dumps({"d": date(2026, 3, 1)}, default=str)        # fallback converter
'{"d": "2026-03-01"}'
```
Non-ASCII text: `json.dumps({"city": "சென்னை"}, ensure_ascii=False)` keeps it readable instead of `ச…` escapes.

### Flattening nested JSON into rows
```python
>>> rows = [{"customer_id": c["customer_id"], "name": c["name"],
...          "city": c["address"].get("city"), "pincode": c["address"].get("pincode"),
...          "tags": "|".join(c.get("tags", []))}
...         for c in customers]
>>> rows[1]
{'customer_id': 2, 'name': 'Bhavna', 'city': 'Mumbai', 'pincode': '400001', 'tags': 'premium|early-adopter'}
```

### ⭐ JSON Lines (.jsonl / NDJSON): one JSON object per line
This is the standard format for logs, Kafka exports and big API dumps. Spark reads it natively with `spark.read.json`. You can stream it line by line, and **one bad line doesn't ruin the whole file**:
```python
>>> good, bad = [], []
>>> with open("practice-data/events.jsonl", encoding="utf-8") as f:
...     for line_no, line in enumerate(f, start=1):
...         try:
...             good.append(json.loads(line))
...         except json.JSONDecodeError as e:
...             bad.append((line_no, str(e)[:30]))
...
>>> len(good), bad
(9, [(8, 'Expecting value: line 2 column')])
>>> with open("output/purchases.jsonl", "w", encoding="utf-8") as f:
...     for e in good:
...         if e["event"] == "purchase":
...             f.write(json.dumps(e) + "\n")
...
104
```
(`104` is the number of characters `f.write` wrote for the one purchase event.)

---

## 5. Compressed files & huge files

```python
>>> import gzip, shutil
>>> with open("practice-data/orders.csv", "rb") as src, gzip.open("output/orders.csv.gz", "wb") as dst:
...     shutil.copyfileobj(src, dst)                     # compress
...
>>> with gzip.open("output/orders.csv.gz", "rt", encoding="utf-8", newline="") as f:   # "rt" = read text
...     sum(1 for _ in csv.DictReader(f))
...
12
```
`zipfile`, `bz2`, `lzma` and `tarfile` work similarly. Note: **a gzip file is not splittable**, so Spark reads one big `.gz` with a single task. Prefer many medium files, or splittable formats like Parquet (Chapter 5).

### Reading in chunks / batches (memory-safe)
```python
>>> from itertools import islice
>>> def batches(iterable, size):
...     it = iter(iterable)
...     while batch := list(islice(it, size)):      # := "walrus" operator: assign and test
...         yield batch
...
>>> with open("practice-data/orders.csv", newline="", encoding="utf-8") as f:
...     sizes = [len(b) for b in batches(csv.DictReader(f), 5)]
...
>>> sizes
[5, 5, 2]
```
Process each batch (validate, insert 1,000 rows into a database, call an API) without ever holding the whole file in memory. Generators are explained in file 10.

---

## 6. Parquet (preview; needs `pip install pyarrow`)

Parquet is the **columnar format** of the data lake (Delta Lake stores its data as Parquet). Unlike CSV, it keeps **data types**, compresses well, and lets readers load only the columns they need.
```python
import pyarrow as pa
import pyarrow.parquet as pq

table = pa.Table.from_pylist([
    {"order_id": 1, "amount": 60800, "status": "DELIVERED"},
    {"order_id": 2, "amount": 800,   "status": "DELIVERED"},
])
pq.write_table(table, "output/orders.parquet", compression="snappy")

t = pq.read_table("output/orders.parquet", columns=["order_id", "amount"])   # column pruning
print(t.schema)          # order_id: int64, amount: int64
print(t.to_pylist())
# pandas: pd.read_parquet("output/orders.parquet") / df.to_parquet(...)  (file 15)
```
| Format | Types kept | Columnar | Splittable | Human-readable | Typical use |
|---|---|---|---|---|---|
| CSV | ❌ | ❌ | ✅ (uncompressed) | ✅ | Exports, Excel, small data |
| JSON / JSONL | Partly | ❌ | JSONL ✅ | ✅ | APIs, events, logs |
| Parquet | ✅ | ✅ | ✅ | ❌ | Data lakes, analytics |
| Avro | ✅ | ❌ (row-based) | ✅ | ❌ | Kafka, streaming |

---

## 7. File-system utilities & safe writes

```python
import shutil, os, tempfile
shutil.copy("a.csv", "backup/a.csv")         # copy a file
shutil.move("landing/a.csv", "archive/")     # move (after processing)
shutil.rmtree("output/tmp")                  # ⚠️ delete a folder tree
os.environ.get("ENV", "dev")                 # environment variable (file 11)
os.listdir("practice-data")                  # older-style listing
```
**Atomic write** (readers never see a half-written file): write to a temp file, then rename it.
```python
from pathlib import Path
import os, json

def write_json_atomic(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj), encoding="utf-8")
    os.replace(tmp, path)           # the rename is atomic on the same file system
```
**Landing → processing → archive pattern:** pick up files from `landing/`, process them, then move them to `archive/` (or `error/`). A rerun won't reprocess the same file. This is the idea behind Auto Loader's checkpoints.

---

## In PySpark
| Python | PySpark |
|---|---|
| `csv.DictReader` | `spark.read.option("header", True).csv(path)` |
| Converting types manually | `.schema("order_id INT, amount INT, …")` or `inferSchema` |
| Skipping bad JSON lines | `.option("mode", "PERMISSIVE")` + `_corrupt_record`, or `badRecordsPath` |
| `json.load` of nested JSON | `spark.read.json(path)` (nested struct columns) |
| JSON Lines | The default format for `spark.read.json` (use `multiLine=True` for normal JSON arrays) |
| gzip | Read transparently, but not splittable |
| pyarrow Parquet | `spark.read.parquet`, `df.write.parquet` |
| `pathlib` on DBFS / Volumes | `dbutils.fs.ls()`, or `/Volumes/...` paths with plain Python |

## Common mistakes
1. Not using `with` (files left open)
2. `open(..., "w")` overwriting data by accident (use `"x"` or check first)
3. Parsing CSV with `split(",")`
4. Forgetting `newline=""` with the csv module (blank lines on Windows)
5. Not specifying `encoding="utf-8"`
6. `f.read()` on a huge file (memory error)
7. Assuming CSV values are typed (they're all strings)
8. `json.load` vs `json.loads` mix-ups (file vs string)

## Interview questions
1. Why use `with open(...)`?
2. How do you read a 50 GB file in Python?
3. `json.load` vs `json.loads`?
4. CSV vs JSON vs Parquet: when do you use each?
5. Why is parsing CSV with `split(",")` wrong?
6. What is JSON Lines, and why is it popular for big data?
7. How do you avoid readers seeing half-written files?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#07-files-and-data-formats))
1. Read `practice-data/products.csv` and print the average price per category.
2. Convert `practice-data/customers.json` into a flat CSV `output/customers_flat.csv` (columns: customer_id, name, city, pincode, tags).
3. Count events per user from `events.jsonl`, skipping and reporting any bad lines.
4. Combine the three `api_orders_page*.json` files into one list and write it to `output/all_orders.jsonl`.
5. Write a function `file_summary(path)` returning `{"rows": n, "columns": [...], "empty_values": {col: count}}` for any CSV.

**Next:** [08-errors-and-logging.md](08-errors-and-logging.md)
