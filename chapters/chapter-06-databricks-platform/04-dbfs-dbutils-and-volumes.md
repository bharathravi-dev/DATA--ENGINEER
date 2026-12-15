# 04: DBFS, dbutils and volumes

> Before you can load data, you need to know **where files live** and how to look at them. Databricks has an old way (DBFS and mounts) and a new way (**Unity Catalog volumes**). You'll meet both at work, but you should build only with the new one. Along the way you'll learn `dbutils`, Databricks' toolbox of helper functions.

## What you'll learn
- Where your data files actually live (cloud object storage)
- What **DBFS** and **mounts** were, and why they are deprecated
- What a **volume** is and its path format `/Volumes/catalog/schema/volume/`
- The main `dbutils` helpers: `fs`, `widgets`, `secrets`, `notebook`
- How to move around files with `%fs`, `LIST` and Python

---

## 1. Files really live in object storage

Whatever paths Databricks shows you, the bytes sit in your cloud's **object storage**: Amazon S3, Azure Data Lake Storage Gen2 (ADLS) or Google Cloud Storage (GCS). Object storage is like a giant, cheap, very durable locker room. Each file is a locker with a long name (its **key**), and there are no real folders, just names that contain `/`.

| Cloud | Storage | A path looks like |
|---|---|---|
| AWS | S3 | `s3://foodrun-lake/raw/orders/2026-03-01.json` |
| Azure | ADLS Gen2 | `abfss://raw@foodrunlake.dfs.core.windows.net/orders/2026-03-01.json` |
| GCP | GCS | `gs://foodrun-lake/raw/orders/2026-03-01.json` |

The HDFS you met in Chapter 5 did the same job inside your own cluster. Object storage replaced it in the cloud because storage and compute can grow separately (lesson 01).

The question is: **how does a notebook get permission to read `s3://foodrun-lake/...`?** The old and new answers are very different.

---

## 2. The old way: DBFS root and mounts (deprecated)

**DBFS** (Databricks File System) is a layer that shows storage as paths starting with `dbfs:/`.

- **DBFS root** is a storage bucket created with the workspace. People used `dbfs:/FileStore/` and `dbfs:/tmp/` for everything.
- **Mounts** linked a bucket to a path like `/mnt/raw`, using one set of credentials. **Everyone** in the workspace who could reach the path could read it with those credentials.

```python
# OLD CODE you will see at work. Don't write new code like this.
dbutils.fs.mount("s3a://foodrun-lake", "/mnt/foodrun")
df = spark.read.json("/mnt/foodrun/raw/orders/")
```

Why they are deprecated:

| Problem | What it means |
|---|---|
| No per-user permissions | A mount uses one credential for everyone |
| No audit of who read what | Hard to answer "who read customer data last month?" |
| Tied to one workspace | Another workspace can't see the same mount |
| Secrets in code or config | Keys often ended up in notebooks |

Databricks recommends Unity Catalog volumes and external locations instead (⚠️ VERIFY: the exact deprecation status page. On Free Edition, DBFS root and mounts are not available at all).

---

## 3. The new way: Unity Catalog volumes

A **volume** is a Unity Catalog object that holds **files** (not tables). It sits in the same three-level namespace as tables (lesson 10):

```
catalog      →  schema   →  volume
foodrun_dev  →  raw      →  landing

path: /Volumes/foodrun_dev/raw/landing/orders/orders_2026-03-01_part1.json
```

| | Volume | Table |
|---|---|---|
| Holds | Any files: JSON, CSV, images, PDFs, jars | Rows and columns |
| Read with | File paths, `spark.read`, Python `open()` | SQL, `spark.table()` |
| Permissions | `READ VOLUME`, `WRITE VOLUME` | `SELECT`, `MODIFY` |

There are two kinds, the same idea as managed and external tables (lesson 11):

- **Managed volume**: Databricks chooses the storage folder. Deleting the volume deletes the files.
- **External volume**: points at a folder you already have in your bucket. Deleting the volume leaves the files.

The project creates three managed volumes in [00_unity_catalog_setup.sql](project/databricks/00_unity_catalog_setup.sql):

```sql
CREATE VOLUME IF NOT EXISTS foodrun_dev.raw.landing     COMMENT 'Upload FoodRun order JSON files here';
CREATE VOLUME IF NOT EXISTS foodrun_dev.raw.checkpoints COMMENT 'Auto Loader schema + checkpoint folders';
CREATE VOLUME IF NOT EXISTS foodrun_dev.raw.reference   COMMENT 'restaurants.csv';
```

Typical uses: a **landing zone** for incoming files, **checkpoints** for streaming, reference CSVs, ML model files, libraries.

---

## 4. `dbutils`: the toolbox

`dbutils` exists only on Databricks (in notebooks, and through the SDK/Databricks Connect). It has several modules:

| Module | What it does | Lesson |
|---|---|---|
| `dbutils.fs` | List, copy, move, delete files | here |
| `dbutils.widgets` | Notebook parameters | 02, 14 |
| `dbutils.secrets` | Read passwords and keys safely | 13 |
| `dbutils.notebook` | Run another notebook and get a return value | 14 |
| `dbutils.jobs.taskValues` | Pass small values between job tasks | 14 |

Run `dbutils.help()` or `dbutils.fs.help()` to see everything.

### File commands

```python
base = "/Volumes/foodrun_dev/raw/landing/orders/"

display(dbutils.fs.ls(base))                       # list files: path, name, size, modificationTime
dbutils.fs.mkdirs(base + "archive/")               # make a folder
dbutils.fs.cp(base + "orders_2026-03-01_part1.json", base + "archive/")   # copy
dbutils.fs.head(base + "orders_2026-03-01_part1.json", 300)               # first 300 bytes
dbutils.fs.rm(base + "archive/", recurse=True)     # delete a folder. Careful!
```

The same thing with the `%fs` magic and SQL:

```
%fs ls /Volumes/foodrun_dev/raw/landing/orders/
```

```sql
LIST '/Volumes/foodrun_dev/raw/landing/orders/';
```

Because volumes look like a normal folder, plain Python works too:

```python
import os
print(os.listdir("/Volumes/foodrun_dev/raw/landing/orders/"))
with open("/Volumes/foodrun_dev/raw/reference/restaurants.csv") as f:
    print(f.readline())          # header line: restaurant_id,restaurant_name,cuisine,city
```

⚠️ `dbutils.fs.rm(..., recurse=True)` has no recycle bin. In production, only pipelines with tightly scoped permissions should delete files.

---

## 5. Uploading files to a volume

Three ways, from simplest to most automated:

1. **UI:** Catalog → `foodrun_dev` → `raw` → `landing` → **Upload to this volume**. Good for this chapter.
2. **CLI:** `databricks fs cp ./orders_2026-03-01_part1.json dbfs:/Volumes/foodrun_dev/raw/landing/orders/` (⚠️ VERIFY: the CLI uses a `dbfs:` prefix for volume paths).
3. **Upstream system:** the app writes directly into the cloud bucket behind an **external** volume or location. This is how production works.

### Try it (Free Edition)
1. Run the setup notebook [00_unity_catalog_setup.sql](project/databricks/00_unity_catalog_setup.sql), or create one volume by hand in the catalog you were given.
2. On your laptop, run `python3 generate_orders.py --batch 1` inside `project/`. Upload the two JSON files into `.../landing/orders/`.
3. Run `display(dbutils.fs.ls("/Volumes/.../landing/orders/"))`. Check the sizes.
4. Run `dbutils.fs.head(...)` on part1 and read the first order.
5. Try a DBFS path such as `dbutils.fs.ls("dbfs:/FileStore")` and write down what happens on Free Edition.

---

## Summary

- Files really live in **object storage** (S3, ADLS, GCS).
- **DBFS root and mounts** are the old way: one shared credential, no per-user audit. Don't build new things on them.
- **Volumes** hold files inside Unity Catalog: `/Volumes/catalog/schema/volume/...`, with `READ VOLUME`/`WRITE VOLUME` permissions.
- `dbutils.fs` (or `%fs`, `LIST`, plain Python) lists, copies and deletes files.
- `dbutils` also has widgets, secrets, notebook and job helpers.

**Next:** [05: Git folders](05-git-folders.md)
