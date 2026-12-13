# 16: Bundles, SQL warehouses and dashboards

> So far you've built things by clicking: a job in the UI, a pipeline in the UI. That works for one person on one day. A team needs the job and pipeline as **files in Git**, deployed the same way to dev and prod. That is what **bundles** do. This lesson then goes to the other end of the lakehouse: **SQL warehouses** that run analysts' queries, **AI/BI dashboards** that show FoodRun's gold numbers, **Genie** for questions in plain English, and **Databricks Connect** for writing code in your own IDE.

## What you'll learn
- The Databricks CLI and how to sign in
- **Bundles** (Declarative Automation Bundles, formerly Databricks Asset Bundles): FoodRun's `databricks.yml` line by line
- `bundle init`, `validate`, `deploy`, `run`, `destroy`
- **SQL warehouse** types: serverless, pro, classic
- **AI/BI dashboards** and **Genie**
- **Databricks Connect**: run Spark code from VS Code against Databricks compute

> Read-along with ⚠️ VERIFY marks: the CLI is not installed on the machine these notes were written on, and the bundle has not been deployed. Commands are from the Databricks docs (checked 2026-12-13).

---

## 1. The Databricks CLI

The CLI is a single program that talks to your workspace's REST API. You already met `databricks secrets ...` in lesson 13.

```bash
# macOS (Homebrew). Other options: see the docs' "Install the Databricks CLI" page.
brew tap databricks/tap
brew install databricks

databricks --version                 # bundles need v0.218.0 or newer

# Sign in through the browser (OAuth); saves a profile in ~/.databrickscfg
databricks auth login --host https://YOUR-WORKSPACE.cloud.databricks.com

databricks current-user me           # check who you are signed in as
```

⚠️ VERIFY the install steps on the docs page for your OS. Don't paste a personal access token into scripts. OAuth login, or a service principal in CI (lesson 13 and Chapter 19), is safer.

---

## 2. Why bundles?

**Analogy:** clicking a job together in the UI is like cooking from memory. A **bundle** is the **written recipe**. Anyone can cook it again, in any kitchen (dev or prod), and when the recipe changes, Git shows exactly what changed.

| Without bundles | With bundles |
|---|---|
| Job settings live only in the workspace | Job settings live in YAML in Git |
| "Who changed the schedule?" Nobody knows | `git log resources/foodrun.yml` |
| Copy the job by hand to prod, hope it matches | `databricks bundle deploy -t prod` |
| Notebook paths, catalog names hardcoded | Variables per target: `${var.catalog}` |

Name check: the docs now call them **Declarative Automation Bundles (formerly Databricks Asset Bundles)**. Most blogs, job ads and older answers say **DABs** or **asset bundles**. They are the same thing.

---

## 3. FoodRun's bundle, line by line

```
project/databricks/
├── databricks.yml                ← the bundle root
├── resources/
│   └── foodrun.yml               ← the job and pipeline (lesson 14, lesson 15)
├── 00_unity_catalog_setup.sql
├── 01_autoloader_bronze.py
├── 02_copy_into.sql
└── 03_lakeflow_pipeline.py
```

### `databricks.yml`

```yaml
bundle:
  name: foodrun_lakehouse

include:
  - resources/*.yml

variables:
  catalog:
    description: Unity Catalog catalog the job and pipeline write to
    default: foodrun_dev

targets:
  dev:
    mode: development          # names get a [dev yourname] prefix; schedules are paused
    default: true
    workspace:
      host: https://YOUR-WORKSPACE.cloud.databricks.com

  prod:
    mode: production
    workspace:
      host: https://YOUR-WORKSPACE.cloud.databricks.com
    variables:
      catalog: foodrun_prod
```

| Part | Meaning |
|---|---|
| `bundle.name` | The bundle's name; also part of where files are uploaded in the workspace |
| `include` | Pull in more YAML files. Keeps `databricks.yml` short as resources grow |
| `variables.catalog` | A variable with a default. Used as `${var.catalog}` in `foodrun.yml` |
| `targets` | The environments you can deploy to. `-t dev` or `-t prod` picks one |
| `default: true` | `dev` is used when you don't pass `-t` |
| `mode: development` | Safe-for-experiments behaviour (see below) |
| `mode: production` | Stricter checks for the real deployment (⚠️ VERIFY which checks) |
| `prod.variables.catalog` | Overrides the default: in prod, everything writes to `foodrun_prod` |

**What `mode: development` does** (⚠️ VERIFY, not confirmed on the pages checked): resource names get a prefix like `[dev yourname]` so two developers don't overwrite each other's jobs, and **schedules and triggers are paused** so your dev copy doesn't run at 06:00 every day. The comment in the file says the same.

### `resources/foodrun.yml`: the pipeline part

```yaml
resources:
  pipelines:
    foodrun_pipeline:
      name: foodrun-pipeline
      catalog: ${var.catalog}
      schema: lakehouse
      serverless: true
      libraries:
        - file:
            path: ../03_lakeflow_pipeline.py
      configuration:
        landing_path: /Volumes/${var.catalog}/raw/landing/orders/
        restaurants_path: /Volumes/${var.catalog}/raw/reference/restaurants.csv
```

| Key | Meaning |
|---|---|
| `foodrun_pipeline` | Bundle key. The job refers to it as `${resources.pipelines.foodrun_pipeline.id}` |
| `catalog` / `schema` | Where the pipeline's tables are published (lesson 15) |
| `serverless: true` | No cluster settings needed |
| `libraries` | The source files of the pipeline; path relative to this YAML file |
| `configuration` | Key/value settings the code reads with `spark.conf.get(...)` |

The job part was covered line by line in lesson 14.

---

## 4. The bundle workflow

```bash
cd project/databricks

databricks bundle validate             # check the YAML; prints the resolved settings
databricks bundle deploy -t dev        # upload files, create/update the job and pipeline
databricks bundle run -t dev foodrun_daily     # start the job now and follow its progress
databricks bundle destroy -t dev       # delete what this bundle deployed (asks first)
```

| Command | What it does | Danger level |
|---|---|---|
| `bundle init` | Start a new bundle from a template (it asks a few questions) | None |
| `bundle validate` | Checks syntax and references, without changing anything | None |
| `bundle deploy -t T` | Makes the workspace match the files for target T | Medium: it **changes** jobs and pipelines |
| `bundle run -t T KEY` | Runs a job or pipeline by its bundle key | Medium: real compute, real writes |
| `bundle destroy -t T` | **Permanently deletes** the deployed resources | High: asks for confirmation unless `--auto-approve` |

`deploy` is **declarative**, like the pipeline in lesson 15. You describe the end state, and the CLI creates, updates or deletes resources to match. If you delete a job from the YAML and deploy, the job is removed from the workspace.

A typical team flow (Chapter 19 does this with CI):

```
feature branch ──► deploy -t dev ──► test ──► merge to main ──► CI runs deploy -t prod
                   (your [dev] copy)                            (as a service principal)
```

---

## 5. SQL warehouses: compute for SQL

Lesson 03 covered clusters for notebooks and jobs. **SQL warehouses** are compute built for **SQL queries**: the SQL editor, dashboards, Genie, and BI tools like Power BI or Tableau that connect over JDBC/ODBC.

| Type | Features | Starts in | Where compute runs |
|---|---|---|---|
| **Serverless** | Photon, Predictive IO, Intelligent Workload Management (IWM) | ~2–6 seconds | Databricks' account |
| **Pro** | Photon, Predictive IO | ~4 minutes | Your cloud account |
| **Classic** | Photon | ~4 minutes | Your cloud account |

- **Photon:** Databricks' fast C++ query engine.
- **Predictive IO:** speeds up reading and selective queries.
- **IWM:** scales serverless warehouses up and down as queries arrive.

**Settings that matter most for cost:**
- **Size** (T-shirt sizes such as 2X-Small … 4X-Large): how big one cluster is. Bigger means faster single queries.
- **Scaling** (min/max clusters): more clusters handle **more people at once**, not faster single queries.
- **Auto stop:** stop after N idle minutes. On serverless this can be short, because starting again takes seconds.

**FoodRun choice:** a few analysts and one dashboard → one small **serverless** warehouse with a short auto stop. (⚠️ VERIFY: Free Edition gives you one small serverless warehouse with limits.)

```sql
-- Runs on a SQL warehouse, in the SQL editor
SELECT order_date, city, orders, revenue, avg_order
FROM   foodrun_dev.lakehouse.gold_daily_city_revenue
ORDER  BY order_date, revenue DESC;
```

---

## 6. AI/BI dashboards

**AI/BI dashboards** are Databricks' built-in dashboards (they replaced the older "legacy" SQL dashboards).

The parts:
1. **Datasets:** SQL queries (or tables) the dashboard reads. Example: the query above.
2. **Widgets:** charts, tables and counters built on the datasets. An AI assistant can draft a chart from a sentence like "revenue by city as a bar chart".
3. **Filters:** date pickers or dropdowns shared across widgets, such as city.
4. **Publish:** creates a read-only copy for viewers. Choose whether viewers query with **your** credentials or **their own** (⚠️ VERIFY current option names). With their own credentials, lesson 12's row filters apply: the Chennai manager sees only Chennai.
5. **Schedule:** refresh and email a snapshot, for example every morning after the 06:00 job.

FoodRun's first dashboard (numbers from the local run, lesson 17):

| Widget | Dataset | What it shows |
|---|---|---|
| Counter | Delivered orders | **2633** delivered orders over 3 days |
| Line chart | `gold_daily_city_revenue` | Revenue per day, one line per city |
| Bar chart | Restaurant leaderboard | Biryani Junction leads revenue (328,361) |
| Pie or bar | Payment mix | UPI 59.1%, Card 25.3%, Cash 15.5% |

---

## 7. Genie: ask questions in plain English

**Genie** lets business users ask questions like *"Which city had the highest average order value on 2 March?"*. Genie writes the SQL, runs it on a SQL warehouse and shows the answer and the SQL.

It works well only when someone (you, the data engineer) **curates** it:
- Give it a **small set of clean gold tables**, not all of bronze.
- Add **table and column comments** (Unity Catalog, lesson 10). Genie reads them.
- Add **instructions and example SQL** for business terms: "revenue means `total_amount` of DELIVERED orders only".
- Check the answers. Genie always shows its SQL, so it can be verified.

Users only see data they have access to in Unity Catalog. Genie does not bypass grants.

The product family has grown, and the docs now mention **Genie One**, **Genie Agents** and **Genie Code** (⚠️ VERIFY: what each does and whether "Genie Agents" is the new name for "Genie spaces"). The data engineer's job stays the same: good tables, good comments, good definitions.

---

## 8. Databricks Connect: your IDE, Databricks compute

Writing everything in browser notebooks gets painful for bigger code: you get no proper debugger, refactoring or unit tests. **Databricks Connect** is a client library, built on **Spark Connect**, that lets code in VS Code, PyCharm or a plain Python script run its Spark work **on Databricks compute**.

```python
# pip install databricks-connect      (⚠️ VERIFY: version must match your compute's runtime)
from databricks.connect import DatabricksSession

spark = DatabricksSession.builder.getOrCreate()      # uses your CLI profile

df = spark.read.table("foodrun_dev.lakehouse.gold_daily_city_revenue")
df.filter("city = 'Chennai'").show()                  # runs on Databricks, prints locally
```

| Runs locally | Runs on Databricks |
|---|---|
| Your Python code, debugger, breakpoints, unit tests | Spark DataFrame operations and SQL |

The **Databricks extension for VS Code** combines this with bundles: sync code, run files on a cluster, debug (⚠️ VERIFY current features).

Where it fits in the chapter:
- **Notebooks:** exploring and quick checks (lesson 02)
- **Git folders:** notebooks in Git (lesson 05)
- **Databricks Connect + IDE:** real modules with tests
- **Bundles:** deploying it all

### Try it
1. Add a `staging` target to `databricks.yml` that writes to a catalog called `foodrun_staging`. Which keys do you need?
2. A teammate deploys with `-t dev` and you also deploy with `-t dev`. Why don't you overwrite each other's job? (Assume `mode: development` behaves as described.)
3. You removed the `refresh_pipeline` task from `foodrun.yml` and ran `bundle deploy -t prod`. What happens to that task in the prod job?
4. Twenty analysts open the dashboard at 09:00 and queries queue. Do you raise the warehouse **size** or the **max clusters**? Why?
5. Genie answers "revenue on 2 March" with 410,000, but your gold table says 389,812. What is the most likely cause, and how do you fix Genie (not the data)?

---

## Summary

- The **Databricks CLI** signs in with OAuth and drives everything: secrets, bundles, jobs.
- **Bundles** (DABs) keep jobs and pipelines as YAML in Git. Use **variables** and **targets** for dev and prod, and `validate` → `deploy` → `run`. `destroy` is permanent.
- **SQL warehouses** run SQL. Serverless starts in seconds. Size makes one query faster; more clusters serve more users.
- **AI/BI dashboards** show gold tables. Publish with viewers' own credentials so row filters apply.
- **Genie** answers plain-English questions, and only as well as you curate its tables, comments and definitions.
- **Databricks Connect** runs Spark code from your IDE on Databricks compute.

**Next:** [17: Mini-project, FoodRun lakehouse](17-mini-project-foodrun-lakehouse.md)
