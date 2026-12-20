# 06: The Transaction Log and ACID ⭐⭐

> The `_delta_log` folder **is** the table. Everything Delta can do comes from a handful of small JSON files in that folder. In this lab you open them and read them like a diary: which files were added, which were removed, what the schema is, and what happens when two jobs try to change the table at the same moment.

## What you'll learn
- What's in `_delta_log`: commit files, checksums, checkpoints, `_last_checkpoint`
- The **actions** inside a commit: `add`, `remove`, `metaData`, `protocol`, `commitInfo`
- How a reader builds the current table from the log
- Checkpoints every 10 commits, and why they exist
- **Optimistic concurrency**: two writers, one wins, one gets `ConcurrentAppendException`
- How Delta gives you each letter of **ACID**

**Lab:** [project/labs/lab_06_transaction_log.py](project/labs/lab_06_transaction_log.py) · output in [results/labs/lab_06_transaction_log.txt](project/results/labs/lab_06_transaction_log.txt)

---

## 1. The folder after three commits

The lab writes 1,000 orders (v0), appends 200 (v1), then deletes some (v2):

```
    _delta_log now holds:
      00000000000000000000.crc
      00000000000000000000.json
      00000000000000000001.crc
      00000000000000000001.json
      00000000000000000002.crc
      00000000000000000002.json
      _staged_commits
```

| File | What it is |
|---|---|
| `00000000000000000000.json` | **Commit 0.** 20-digit, zero-padded version number. One file per commit |
| `....crc` | A checksum file with table stats (size, number of files) used to check the log is consistent |
| `_staged_commits/` | A folder used by newer Delta versions for coordinated (catalog-managed) commits. Empty here. ⚠️ VERIFY details in the protocol doc if you need them |

---

## 2. What's inside each commit

A commit file is **JSON lines**: one action per line. The lab prints a summary:

```
    version 0:
      commitInfo : operation=WRITE
      metaData   : 10 columns (order_id, order_ts, order_date ...)
      protocol   : minReader=1 minWriter=2
      add        : part-00000-88e1050c-ba...  rows=500  14239 bytes
      add        : part-00001-7f565712-d6...  rows=500  13889 bytes
    version 1:
      commitInfo : operation=WRITE
      add        : part-00000-423fe292-2f...  rows=200  7595 bytes
    version 2:
      commitInfo : operation=DELETE
      remove     : part-00000-88e1050c-ba...  dataChange=True
      remove     : part-00001-7f565712-d6...  dataChange=True
      remove     : part-00000-423fe292-2f...  dataChange=True
      add        : part-00000-edc80c63-24...  rows=882  22511 bytes
      add        : part-00001-dcc9c000-55...  rows=168  6922 bytes
    rows now: 1050
    parquet files on disk: 5 | files the log uses: 2
```

| Action | Meaning |
|---|---|
| `commitInfo` | Who/what/when: operation, parameters, metrics (shown by `DESCRIBE HISTORY`) |
| `metaData` | Table id, **schema** (as JSON), partition columns, table properties. Written at creation and whenever these change |
| `protocol` | The minimum reader and writer versions (or **table features**) a client must support to touch this table |
| `add` | "This Parquet file is now part of the table." Carries path, size, partition values and **stats** (row count, min, max, null count per column) |
| `remove` | "This file is no longer part of the table" (it stays on disk until `VACUUM`) |

A raw `add` line looks roughly like this (shortened):

```json
{"add":{"path":"part-00000-88e1050c....snappy.parquet","size":14239,"partitionValues":{},
 "modificationTime":1797150000000,"dataChange":true,
 "stats":"{\"numRecords\":500,\"minValues\":{\"order_id\":1,\"total_amount\":80,...},
           \"maxValues\":{\"order_id\":500,\"total_amount\":1100,...},\"nullCount\":{...}}"}}
```

Those `minValues` / `maxValues` are why Delta can skip files without opening them (lesson 10).

**Notice version 2:** the `DELETE` didn't edit any file. It removed all three files and added two new ones holding the 1,050 surviving rows. Five Parquet files are on disk; the log uses two.

---

## 3. How a reader finds the current table

```
read _last_checkpoint (if any) ─► load that checkpoint (a Parquet file of all live actions)
        │
        ▼
replay every commit JSON after it, in order:
   add  X  → X is in the set
   remove X → X is out of the set
        │
        ▼
the set of files left = the table at the latest version
```

This is called **log replay**. Because files are named by version, "the latest version" is simply the highest-numbered commit file.

---

## 4. Checkpoints

Replaying 50,000 JSON files would be slow. So every so often Delta writes a **checkpoint**: one Parquet file holding the complete current state.

```
== 3. Keep appending until version 10: a checkpoint appears ==
      00000000000000000010.checkpoint.parquet
      _last_checkpoint
    _last_checkpoint says: {"version":10,"size":15,"sizeInBytes":22874,"numOfAddFiles":10,...}
    rows in the checkpoint file, by action type:
      protocol  1
      metaData  1
      add       10
      remove    3
```

- Open-source Delta writes a checkpoint **every 10 commits** by default (`delta.checkpointInterval`). Databricks may use different intervals; ⚠️ VERIFY on your runtime.
- `_last_checkpoint` points readers straight at it, so they replay at most a few JSON files.
- The checkpoint keeps recent `remove` actions as **tombstones**, so `VACUUM` knows which files are safe to delete.
- Old commit JSONs are cleaned up after `delta.logRetentionDuration` (30 days by default). That's also the limit on how far back time travel can go, together with `VACUUM` (lesson 07).

---

## 5. Two writers at the same time: optimistic concurrency

Delta doesn't lock the table. Each writer:

1. Reads the latest version (say v0) and does its work, writing new Parquet files.
2. Tries to create the next commit file, `...0001.json`, using an operation that **fails if the file already exists** ("put-if-absent").
3. If it wins, done. If someone else already wrote v1, it checks: *did their changes touch what I read?* If not, it retries as v2. If yes, it fails with a **conflict exception**.

The lab runs a slow `UPDATE` (A) and a quick `DELETE` (B) on the same rows:

```
== 4. Two writers at the same time on the same rows ==
    B (quick DELETE) : committed
    A (slow UPDATE)  : FAILED [DELTA_CONCURRENT_APPEND] ConcurrentAppendException: Files were added to the root of the table by a concurrent update. Please try the operation again.
    v0 WRITE
    v1 DELETE
```

B committed v1. A then found that v1 had rewritten files it had read, so it gave up rather than silently overwrite B's work. The table has exactly the history you'd expect.

| Exception | Typical cause | Usual fix |
|---|---|---|
| `ConcurrentAppendException` | Another job added files in the area you read | Retry; partition or cluster so jobs touch different data; add the partition to the `MERGE` condition |
| `ConcurrentDeleteReadException` | Another job removed a file you read | Retry |
| `ConcurrentDeleteDeleteException` | Both jobs removed the same file (e.g. two `OPTIMIZE`s) | Don't run two compactions at once |
| `MetadataChangedException` | Someone changed the schema or properties | Retry |

Two plain **appends** never conflict: neither reads anything the other changes. **Row-level concurrency** on Databricks (with deletion vectors) reduces conflicts further for UPDATE/DELETE/MERGE on different rows of the same file; ⚠️ VERIFY its availability for your runtime.

**Object storage note:** put-if-absent is native on Azure and GCS, and on S3 since conditional writes arrived in 2024. Older open-source setups on S3 needed a DynamoDB-based `LogStore` for multi-cluster writes. ⚠️ VERIFY the current guidance in the Delta docs before running multiple writers on S3 without Databricks.

---

## 6. ACID, letter by letter

| Letter | Means | How Delta does it |
|---|---|---|
| **A**tomicity | All of a write or none of it | The commit JSON is written in one step. Files without a commit are ignored (lesson 05's crash) |
| **C**onsistency | Data follows the table's rules | Schema enforcement, `NOT NULL` and `CHECK` constraints are checked before commit (lesson 09) |
| **I**solation | Concurrent jobs don't see each other's half-done work | Readers use a snapshot (one version). Writers use optimistic concurrency. Default level for writes: **WriteSerializable** |
| **D**urability | A committed change survives crashes | Commits and data live in cloud storage, which is replicated |

Delta transactions are **per table**. Updating two tables "together" is two separate commits. If you need multi-table consistency, design for it: write the second table from the first idempotently, or use Databricks multi-statement transactions where available (⚠️ VERIFY: a newer feature, check the docs).

---

## Try it
1. Run the lab, then `cat project/work/lab06/orders/_delta_log/00000000000000000002.json | python -m json.tool --json-lines | head -60`. Find the `stats` of one `add`. What are the min and max `order_id`?
2. Without Spark, write 10 lines of Python that replay the JSON commits (ignore checkpoints) and print the list of live files. Compare with `DESCRIBE DETAIL`'s `numFiles`.
3. Two nightly jobs both `MERGE` into `silver.orders`, one for Mumbai, one for Chennai, and keep failing with `ConcurrentAppendException`. The table is partitioned by `city`. What one change to the `MERGE` condition usually fixes it, and why?
4. Why does Delta not need a database server to coordinate writers, while Hive ACID (Ch 5) needed the metastore's lock manager?

Solutions: [17-solutions.md](17-solutions.md#06-the-transaction-log).

---

**Next:** [07: Time Travel and RESTORE](07-time-travel-and-restore.md)
