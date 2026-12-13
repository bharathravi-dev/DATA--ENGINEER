# 02: The workspace and notebooks

> A **workspace** is your team's home inside Databricks: folders, notebooks, jobs, and the people who can use them. A **notebook** is where you write and run code, one small block at a time. This lesson is a guided tour, so you know where things are before you write real pipelines.

## What you'll learn
- What a workspace is, and how it relates to a Databricks **account**
- The main areas of the sidebar
- What a notebook is: cells, languages, and the "attached compute"
- **Magic commands**: `%sql`, `%python`, `%md`, `%run`, `%pip`
- How a notebook looks as a plain file (the format used in this chapter's project)
- Good notebook habits, and when **not** to use a notebook

---

## 1. Account vs workspace

| Word | Plain meaning | Analogy |
|---|---|---|
| **Account** | Your company's whole Databricks subscription. Users, billing, and the Unity Catalog metastore live here | The company |
| **Workspace** | One environment inside the account, with its own URL, folders, notebooks and jobs | One office building |

Companies often have several workspaces, for example `dev`, `staging` and `prod`, or one per business unit. All of them can share **one Unity Catalog metastore** per cloud region, so the same tables can be seen from every workspace (lesson 10).

Free Edition gives you one account with one workspace.

---

## 2. A tour of the sidebar

Names move around between releases (⚠️ VERIFY on your screen), but you will usually find:

| Area | What's in it | Used in lesson |
|---|---|---|
| **Workspace** | Folders and files: notebooks, Python files, SQL files, Git folders | 02, 05 |
| **Catalog** | Unity Catalog: catalogs → schemas → tables, views, volumes | 10–12 |
| **Compute** | Clusters, SQL warehouses, pools, policies (much of this is hidden on Free Edition) | 03, 16 |
| **Jobs & Pipelines** | Scheduled jobs and Lakeflow pipelines | 14, 15 |
| **SQL Editor / Queries / Dashboards** | Analyst-style SQL work and AI/BI dashboards | 16 |
| **Data ingestion** | Wizards to upload files or connect sources | 06 |

Your personal folder is `/Workspace/Users/<your-email>/`. Shared team code usually goes under `/Workspace/Shared/` or, better, a Git folder (lesson 05).

---

## 3. What a notebook is

A notebook is a page made of **cells**. Each cell holds code or text. You run cells one at a time, see the result under each one, and keep the results.

```
┌─ notebook: explore_orders ───────── attached to: Serverless ─┐
│ [1] %md  # Look at today's orders                           │
│ [2] df = spark.read.json("/Volumes/.../orders/")             │
│ [3] display(df.limit(10))       → a table appears here      │
│ [4] %sql SELECT status, count(*) FROM ... GROUP BY status   │
└───────────────────────────────────────────────────────────────┘
```

Three ideas to hold on to:

1. **A notebook does nothing until it is attached to compute.** The code runs on a cluster or on serverless compute (lesson 03), not in your browser.
2. **There is always a `spark` object.** On Databricks you never write `SparkSession.builder...`. The session is already there, called `spark`. In this chapter's local project, `local/common.py` builds one by hand because your laptop doesn't have one.
3. **Each notebook has a default language** (Python, SQL, Scala or R; on Free Edition, Python or SQL). You can switch language for a single cell with a magic command.

`display(df)` is a Databricks helper that shows a DataFrame as a sortable table with a chart button. On plain Spark you would use `df.show()`.

---

## 4. Magic commands

A magic command is the first line of a cell, starting with `%`.

| Magic | What it does | Example |
|---|---|---|
| `%python` | Run this cell as Python | In a SQL notebook |
| `%sql` | Run this cell as SQL. The result shows as a table | `%sql SELECT count(*) FROM foodrun_dev.bronze.orders` |
| `%md` | Write formatted text (Markdown) | Headings and notes for readers |
| `%run ./other_notebook` | Run another notebook **inside** this one, sharing its variables and functions | Load shared helper functions |
| `%pip install pkg` | Install a Python library for this notebook's session | `%pip install faker` |
| `%sh` | Run a shell command on the driver machine (not on all compute types; ⚠️ VERIFY on serverless) | `%sh ls /tmp` |
| `%fs` | Short for `dbutils.fs` (lesson 04) | `%fs ls /Volumes/foodrun_dev/raw/landing/` |

Python and SQL can share data through **temporary views**:

```python
# Python cell
orders = spark.read.json("/Volumes/foodrun_dev/raw/landing/orders/")
orders.createOrReplaceTempView("orders_v")
```

```sql
-- %sql cell
SELECT status, count(*) AS n FROM orders_v GROUP BY status
```

---

## 5. A notebook as a plain file

When you export a notebook as a "source file", or keep it in Git, it becomes a normal `.py` or `.sql` file with special comment lines. All the notebooks in `project/databricks/` are written this way, so you can read them in any editor **and** import them into Databricks.

```python
# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze: load orders with Auto Loader

# COMMAND ----------

catalog = dbutils.widgets.get("catalog")

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT count(*) FROM foodrun_dev.bronze.orders
```

| Line | Meaning |
|---|---|
| `# Databricks notebook source` | First line. Tells Databricks "this file is a notebook" |
| `# COMMAND ----------` | A cell boundary |
| `# MAGIC %md` / `# MAGIC %sql` | A cell in another language, one `# MAGIC` per line |

In a `.sql` notebook the comment marker is `--` instead of `#`. Look at [project/databricks/00_unity_catalog_setup.sql](project/databricks/00_unity_catalog_setup.sql) to see one.

Why this matters: plain files give you clean Git diffs and code review. The default notebook format in Git folders may be `.ipynb` (Jupyter) in newer workspaces (⚠️ VERIFY in your workspace's settings). Both work; source files are easier to review.

---

## 6. Widgets: parameters for a notebook

A **widget** is an input box at the top of a notebook. Jobs fill it in when they run the notebook (lesson 14), so the same notebook can run against `dev` or `prod`.

```python
dbutils.widgets.text("catalog", "foodrun_dev")   # name, default value
catalog = dbutils.widgets.get("catalog")
print(f"Loading into {catalog}")
```

You'll see exactly this at the top of [project/databricks/01_autoloader_bronze.py](project/databricks/01_autoloader_bronze.py).

---

## 7. Good habits, and when not to use a notebook

Notebooks are great for **exploring** and for **simple pipelines**. They become a problem when they grow.

| Habit | Why |
|---|---|
| Start with a `%md` cell that says what the notebook does | Future you will forget |
| Make it re-runnable top to bottom | Jobs run it top to bottom, without you clicking |
| Use widgets for anything that changes between dev and prod | No hard-coded `prod` names |
| Put shared logic in `.py` files and import it | Can be unit-tested (Chapter 19) |
| Don't leave `display()` on huge DataFrames in jobs | It costs time and does nothing in a job |
| Keep notebooks in a Git folder | History, review, rollback (lesson 05) |

When **not** to use a notebook: large codebases with many modules, libraries other teams import, and anything that needs proper unit tests. Write normal Python packages, test them locally, and deploy them with bundles (lesson 16). Many teams also develop in their own IDE (VS Code, PyCharm) with **Databricks Connect**, which runs the Spark code on Databricks compute from your laptop.

### Try it (Free Edition)
1. In **Workspace**, create a folder `foodrun`.
2. Create a notebook `hello`, default language Python, and attach it to serverless compute.
3. Run `spark.range(5).show()` and then `display(spark.range(5))`. Compare the two outputs.
4. Add a `%sql` cell: `SELECT current_catalog(), current_schema(), current_user()`. Write down the catalog name. On Free Edition it is probably `workspace` (⚠️ VERIFY), which matters in lesson 10.
5. Export the notebook as a **Source file** and open it in a text editor. Find the `# COMMAND ----------` lines.

---

## Summary

- **Account** = the company subscription; **workspace** = one environment with its own URL.
- A notebook = cells; it runs on attached compute and always has `spark`.
- Magic commands switch language per cell; `%run` includes another notebook.
- Notebooks can be stored as plain `.py` / `.sql` files with `# COMMAND ----------` separators.
- Widgets make notebooks reusable across environments.
- Big codebases belong in Python packages, not giant notebooks.

**Next:** [03: Clusters and compute](03-clusters-and-compute.md)
