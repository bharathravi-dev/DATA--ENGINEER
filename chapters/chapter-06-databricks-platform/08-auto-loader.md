# 08: Auto Loader ⭐

> **Auto Loader** is Databricks' standard way to load files as they arrive. It is a streaming source called `cloudFiles` that finds new files, reads each one **exactly once**, infers and tracks the schema, and keeps fields it doesn't recognise in a **rescued data** column. This is the most important ingestion lesson in the chapter, and it uses real output: the same logic was run locally with open-source Spark.

## What you'll learn
- The few streaming ideas you need: `readStream`, `writeStream`, **checkpoint**, `availableNow`
- The FoodRun bronze notebook, line by line
- What really happened in the local run: three runs, 3,039 rows, nothing loaded twice
- What is **inside a checkpoint** folder (real files)
- Schema inference, `schemaHints` and the five **schema evolution modes**
- How Auto Loader finds new files: directory listing versus file events

---

## 1. Just enough streaming

Chapter 14 covers streaming properly. For Auto Loader you need four ideas:

| Idea | Meaning |
|---|---|
| `spark.readStream` | "Keep watching this source for new data" instead of reading it once |
| `writeStream` | Write each new piece (a **micro-batch**) to the target |
| **Checkpoint** | A folder where Spark writes down what it has already processed |
| **Trigger** | When to run: continuously, every N minutes, or `availableNow` |

`trigger(availableNow=True)` means: **process everything that is new right now, then stop.** You get streaming's memory (no duplicates) with batch's cost (the cluster stops). Most daily ingestion jobs run like this.

```
            files in landing                 checkpoint                    bronze table
day 1   [p1][p2]              ──read──►  "seen: p1, p2"           ──►  1,013 rows
day 2   [p1][p2][p3][p4]      ──read──►  "seen: p1..p4" (p3, p4 new) ──► +1,013 rows
```

---

## 2. The bronze notebook, line by line

From [01_autoloader_bronze.py](project/databricks/01_autoloader_bronze.py) (⚠️ NOT RUN YET on a workspace):

```python
orders = (
    spark.readStream.format("cloudFiles")                   # cloudFiles = Auto Loader
    .option("cloudFiles.format", "json")                    # the files are JSON lines
    .option("cloudFiles.schemaLocation", checkpoint)        # where the inferred schema is saved
    .option("cloudFiles.inferColumnTypes", "true")          # infer INT/BIGINT, not all strings
    .option("cloudFiles.schemaEvolutionMode", "rescue")     # new fields -> _rescued_data, never fail
    .load(landing)
    .select(
        "*",
        F.col("_metadata.file_name").alias("_source_file"),
        F.current_timestamp().alias("_ingested_at"),
    )
)

query = (
    orders.writeStream
    .option("checkpointLocation", checkpoint)               # remembers which files are done
    .trigger(availableNow=True)                             # read everything new, then stop
    .toTable(target)                                        # a managed Delta table in Unity Catalog
)
query.awaitTermination()
```

| Line | Why it's there |
|---|---|
| `format("cloudFiles")` | Turns on Auto Loader |
| `cloudFiles.format` | The format of the files: `json`, `csv`, `parquet`, `avro`, `text`, `binaryFile`, ... |
| `cloudFiles.schemaLocation` | Auto Loader saves the inferred schema here and reuses it next run |
| `cloudFiles.inferColumnTypes` | Without it, JSON and CSV columns are inferred as **strings** |
| `cloudFiles.schemaEvolutionMode` | What to do when a new field appears (section 5) |
| `_metadata.file_name` | Which file each row came from (lesson 06) |
| `checkpointLocation` | The memory. **One checkpoint per stream; never share it** |
| `toTable(target)` | Writes a Delta table, e.g. `foodrun_dev.bronze.orders` |

Here the schema location and the checkpoint are the same folder, a common pattern.

---

## 3. What really happened: the local run

Auto Loader itself is Databricks-only. To get **real** numbers, the project has a laptop version, [local/01_bronze_ingest.py](project/local/01_bronze_ingest.py), built on the same streaming parts:

| Auto Loader (Databricks) | Local script (open-source Spark 4.0.5) |
|---|---|
| `readStream.format("cloudFiles")` | `readStream.format("text")` + `from_json` |
| `checkpointLocation` | `checkpointLocation` (same) |
| `trigger(availableNow=True)` | `trigger(availableNow=True)` (same) |
| `_rescued_data` built in | `_rescued_data` built by hand from unknown JSON keys |
| Delta table | Parquet folder (Delta isn't installed locally) |

[run_local.sh](project/run_local.sh) ran it three times. Real output from [results/run_output.txt](project/results/run_output.txt):

**Run 1: batch 1 arrives (2 files)**
```
micro-batches with data this run: 1
  batch 0: 1013 rows
bronze rows: before=0  added=1013  now=1013
```

**Run 2: no new files**
```
micro-batches with data this run: 0
bronze rows: before=1013  added=0  now=1013
```
Nothing loaded twice. The checkpoint remembered both files.

**Run 3: batches 2 and 3 arrive (4 files)**
```
micro-batches with data this run: 2
  batch 1: 1013 rows
  batch 2: 1013 rows
bronze rows: before=1013  added=2026  now=3039
rows per source file in bronze (rescued = rows with something in _rescued_data):
  orders_2026-03-01_part1.json: rows=506  rescued=1
  orders_2026-03-01_part2.json: rows=507  rescued=0
  orders_2026-03-02_part1.json: rows=506  rescued=0
  orders_2026-03-02_part2.json: rows=507  rescued=1
  orders_2026-03-03_part1.json: rows=506  rescued=506
  orders_2026-03-03_part2.json: rows=507  rescued=507
  example: order_id=120000  _rescued_data={"tip_amount":"20"}
  example: order_id=120001  _rescued_data={"tip_amount":"10"}
```

How to read it:
- Four files arrived, but the local script set `maxFilesPerTrigger` to 2, so it made **two micro-batches** of two files. Auto Loader has the same option: `cloudFiles.maxFilesPerTrigger` (also `cloudFiles.maxBytesPerTrigger`).
- Days 1 and 2 each have **one** rescued row: the broken line, kept whole so nothing is lost.
- Every day-3 row is rescued, because each one has `tip_amount`, which wasn't in the schema. **No error, and no data lost.** Silver later pulls the tip out of `_rescued_data` (lesson 17).

---

## 4. Inside the checkpoint

After run 3, the local checkpoint folder held these files (real):

```
lake/_checkpoints/bronze_orders/
├── metadata          {"id":"9a6bf015-93a8-4a00-9896-c0ba563b3586"}   ← this stream's identity
├── offsets/0 1 2     what each micro-batch PLANNED to read
├── commits/0 1 2     written when a micro-batch FINISHED
└── sources/0/0 1 2   the list of files seen, per batch
```

`sources/0/2`, the files seen in batch 2 (paths shortened):
```
v1
{"path":"file:///.../data/landing/orders/orders_2026-03-03_part1.json","timestamp":1797148267548,"batchId":2}
{"path":"file:///.../data/landing/orders/orders_2026-03-03_part2.json", ... ,"batchId":2}
```

`offsets/2` ends with `{"logOffset":2}`, and `commits/2` contains `{"nextBatchWatermarkMs":0}`.

The rule that makes **exactly once** work:

```
offsets/N written   →   process batch N   →   commits/N written
        ▲                                             │
        └─── crash here? On restart Spark sees offsets/N without commits/N
             and re-runs batch N with the SAME files.
```

Combined with a target that accepts each batch once (Delta does, as does the file sink used locally), a crash never loses or doubles data.

Auto Loader's checkpoint looks a little different: it keeps the files it has seen in a key-value store (RocksDB) inside the checkpoint (⚠️ VERIFY the folder layout), but the idea is the same.

Checkpoint rules:
- **Delete the checkpoint = forget everything.** The next run treats every file as new. With a Delta table as the target, that loads every row a second time ⚠️ VERIFY. Do it only on purpose, together with the table.
- **One checkpoint per stream.** Two streams sharing one will corrupt each other.
- Keep it next to the data it protects, in a volume such as `/Volumes/foodrun_dev/raw/checkpoints/`.

---

## 5. Schema: inference, hints and evolution

On the first run, Auto Loader samples files, infers a schema and saves it under `schemaLocation`. Later runs reuse it, so types don't jump around from day to day.

**Schema hints** fix the types you care about and leave the rest inferred:

```python
.option("cloudFiles.schemaHints", "order_id BIGINT, total_amount DECIMAL(10,2), order_ts TIMESTAMP")
```

When a **new field** shows up (`tip_amount` on day 3), `cloudFiles.schemaEvolutionMode` decides what happens (checked on the Auto Loader schema docs, 2026-12-13):

| Mode | What happens on a new field | Good for |
|---|---|---|
| `addNewColumns` | **Default when you don't give a schema.** The stream **fails once**; the schema is updated; restart and the column is there | Bronze tables that should follow the source |
| `rescue` | Schema never changes; new fields go to `_rescued_data`; never fails | Stable bronze tables (the FoodRun choice) |
| `failOnNewColumns` | The stream fails and stays failed until you change the schema or remove the file | Strict contracts |
| `none` | **Default when you give a schema.** New fields are ignored (and not rescued) | Rarely what you want |
| `addNewColumnsWithTypeWidening` | Like `addNewColumns`, and also widens types (e.g. INT → BIGINT) | Sources whose numbers grow |

"Fails once" with `addNewColumns` surprises people. In a scheduled job you handle it with **retries** (lesson 14): the retry starts with the new schema and succeeds.

### The rescued data column

`_rescued_data` holds, as JSON, anything that didn't fit the schema:
- fields not in the schema (like `tip_amount` in `rescue` mode),
- values with the wrong type (an amount sent as `"abc"`),
- fields whose name differs only in letter case (⚠️ VERIFY).

Each value includes the source file path (⚠️ VERIFY the key name). Whether a totally **broken line** lands there or comes through as a null row is one of this chapter's ⚠️ VERIFY points; the local script keeps the whole line in `_rescued_data`.

---

## 6. How Auto Loader finds new files

| Mode | How it works | Good for |
|---|---|---|
| **Directory listing** (default) | Lists the folder each run and compares with the checkpoint | Small to medium folders; nothing to set up |
| **File notification / file events** | The cloud sends an event for each new file; no full listing | Huge folders with millions of files |

With file events, Databricks sets up the cloud queue for you on a Unity Catalog external location (⚠️ VERIFY the current name, "managed file events", and setup steps). Older code uses `.option("cloudFiles.useNotifications", "true")`.

Start with directory listing. Switch when listing a folder starts to take minutes.

### Try it
Locally (real, repeatable):
```bash
cd project
./run_local.sh                      # all 5 steps, output in results/run_output.txt
ls -R lake/_checkpoints/bronze_orders
cat lake/_checkpoints/bronze_orders/sources/0/2
```
1. Run `python3 local/01_bronze_ingest.py` again. Expect `added=0`.
2. Delete `lake/_checkpoints` only (not `lake/bronze`) and run it again. Predict the bronze count first. The real result surprises most people; [lesson 17, section 3](17-mini-project-foodrun-lakehouse.md#3-part-2-bronze-loading-only-new-files) shows it and explains why you still shouldn't do this.
3. Change `maxFilesPerTrigger` to 1, start fresh with `./run_local.sh`. How many micro-batches does step 3 make?

On Free Edition (⚠️ NOT RUN YET): run the notebook after batch 1, upload batches 2 and 3, run it again, and compare the per-file counts with section 3. Then change the mode to `addNewColumns` on a fresh table and checkpoint, and watch it fail once on day 3.

---

## Summary

- Auto Loader = `readStream.format("cloudFiles")`: each new file read **exactly once**.
- The **checkpoint** is its memory: offsets (planned) → commits (done) → sources (files seen).
- `trigger(availableNow=True)` = streaming memory with batch cost.
- `schemaLocation` keeps the schema stable; `schemaHints` pins types; `inferColumnTypes` avoids all-string columns.
- `schemaEvolutionMode`: `addNewColumns` (default, fails once), `rescue`, `failOnNewColumns`, `none`, `addNewColumnsWithTypeWidening`.
- Real local result: 3 runs, 1,013 + 0 + 2,026 = **3,039** rows; the day-3 tips were rescued, not lost.

**Next:** [09: JDBC sources](09-jdbc-sources.md)
