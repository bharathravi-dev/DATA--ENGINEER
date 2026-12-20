# 23: Lakebase: Serverless Postgres Next to the Lakehouse

> Added 2026-12-20, as a 2026 update. Read it after lesson 22. Lakebase is Databricks' managed Postgres. This lesson explains what problem it solves, then runs every step it can on a **local Postgres**, so you see real output without a Databricks account. The Databricks-only steps are marked **NOT RUN**.

## What you'll learn
- Why an app can't read straight from a Delta table, and why a Postgres next to the lakehouse helps
- **Synced tables**: copying a gold table into Postgres, and the three sync modes
- Why point lookups need a row store with an index
- How the app's own writes (orders, clicks) live in Postgres and get back to the lake
- **Branching**: a copy of the database for each pull request
- What to check before FoodRun moves an app database to Lakebase

**Lab:** [lab_23_lakebase_local.py](project/labs/lab_23_lakebase_local.py) · output in [results/labs/lab_23_lakebase_local.txt](project/results/labs/lab_23_lakebase_local.txt)

---

## 0. The problem in one picture

FoodRun's gold table `restaurant_leaderboard` (lesson 17) knows each restaurant's orders, revenue and rank. The FoodRun **app** wants to show "⭐ Top 3 in Bangalore" on the home screen. That means:

- thousands of small requests a second, each asking for **one row**
- an answer in a few milliseconds
- the app also **writes**: new orders, ratings, favourites

A lakehouse is built for the opposite: big scans over many rows, read by a few analysts. Opening Parquet files for each app request is slow and expensive. So teams copy gold tables into an app database (Postgres, MySQL, DynamoDB) with a nightly script. That copy has its own login, its own permissions and its own outage page.

**Lakebase** is that app database, run by Databricks:

```
  Lakehouse (Delta, Unity Catalog)                  Lakebase (Postgres)
  ┌──────────────────────────────┐   synced table   ┌──────────────────────────┐
  │ gold.restaurant_leaderboard  │ ───────────────► │ restaurant_features      │ ◄── app reads (ms)
  │                              │                  │                          │
  │ bronze.app_orders            │ ◄─────────────── │ app_orders               │ ◄── app writes
  └──────────────────────────────┘   copy back       └──────────────────────────┘
            same Unity Catalog: one set of grants, lineage, audit
```

It is real Postgres, so any Postgres driver, ORM or `psql` works with it. Databricks runs the servers, keeps the data on cheap object storage, and adds the two features this lesson is about: **synced tables** and **branches**.

| | A Postgres you run yourself (RDS, Cloud SQL) | Lakebase |
|---|---|---|
| Who runs it | Your team: sizing, patching, backups | Databricks (serverless) |
| Getting gold data in | Your own nightly export script | **Synced table**, set up in the UI |
| Permissions | Separate Postgres users | Unity Catalog, plus Postgres roles |
| Dev/test copy | Restore a backup (minutes to hours) | **Branch** (seconds, copy-on-write) |
| Idle cost | Pay for the server all day | Can scale down when idle ⚠️ VERIFY for your plan and region |

---

## 1. Run the lab

You need Postgres 14 or newer and the `psql` command. No Spark, no Python packages.

```bash
# macOS (once): brew install postgresql@18 && brew services start postgresql@18
cd chapters/chapter-06-databricks-platform/project
python3 labs/lab_23_lakebase_local.py | tee results/labs/lab_23_lakebase_local.txt
```

The lab uses your default local connection. It creates a database called `foodrun_app_lab23` and drops it at the end. Add `--keep` to leave it there so you can explore it with `psql -d foodrun_app_lab23`. If `psql` is missing or Postgres isn't running, it prints how to fix that and stops.

---

## 2. Synced tables, snapshot mode

A **synced table** is a read-only Postgres table that Databricks keeps filled from a Unity Catalog table. You pick the source table, a primary key and a sync mode. You never write the copy job yourself.

Snapshot mode is the simplest: each sync replaces everything. The lab does the same thing by hand:

```sql
BEGIN;
TRUNCATE restaurant_features;
INSERT INTO restaurant_features (...) VALUES (...);   -- the 6 gold rows
COMMIT;
```

```
  id  name              city       orders  revenue  rank
  --  ----------------  ---------  ------  -------  ----
  1   Biryani Junction  Hyderabad  566     328361   1
  4   Slice Street      Mumbai     448     323968   2
  3   Punjab Dhaba      Bangalore  390     195488   3
  2   Udupi Upahar      Bangalore  652     159056   4
  6   Green Bowl        Mumbai     226     94282    5
  5   Chennai Tiffins   Chennai    351     74571    6
```

These are the real gold numbers from lesson 17. The `TRUNCATE` and the `INSERT` are in **one transaction**. An app reading during the load sees either all the old rows or all the new rows, never an empty table.

---

## 3. Triggered and continuous modes

Copying every row every time is fine for 6 restaurants. It isn't for 50 million customers. The other two modes send **only the rows that changed**:

| Mode | When it copies | What it copies | Good for |
|---|---|---|---|
| **Snapshot** | When you run it (or on a schedule) | Every row | Small tables, or when most rows change |
| **Triggered** | When you run it (or on a schedule) | Only changed rows | Daily or hourly gold tables |
| **Continuous** | All the time, a few seconds behind | Only changed rows | Data the app needs fresh: stock, ETAs |

⚠️ VERIFY: triggered and continuous modes read the source table's **Change Data Feed** (Chapter 7, lesson 11), so turn on `delta.enableChangeDataFeed` on the source table first. Continuous mode keeps a pipeline running, so it costs money even when nothing changes.

The lab copies changed rows the way any upsert would. The next day's gold run says Udupi Upahar overtook Punjab Dhaba:

```sql
INSERT INTO restaurant_features AS t (...) VALUES (...)          -- all 6 rows
ON CONFLICT (restaurant_id) DO UPDATE
    SET orders = EXCLUDED.orders, revenue = EXCLUDED.revenue, rank = EXCLUDED.rank
    WHERE (t.orders, t.revenue, t.rank)
          IS DISTINCT FROM (EXCLUDED.orders, EXCLUDED.revenue, EXCLUDED.rank)
RETURNING restaurant_name;
```

```
Sent 6 rows; Postgres changed 2: Udupi Upahar, Punjab Dhaba
```

- `ON CONFLICT (restaurant_id)` turns the insert into an update when the key already exists. That's why a synced table needs a **primary key**.
- The `WHERE ... IS DISTINCT FROM` skips the 4 rows that didn't change, so Postgres doesn't rewrite them.

---

## 4. Point lookups: why the app wants Postgres

The lab loads 200,000 made-up customers into `customer_features` and asks for one, the way the app does on every screen:

```
EXPLAIN SELECT * FROM customer_features WHERE customer_id = 123456;

  Index Scan using customer_features_pkey on customer_features  (cost=0.42..8.44 rows=1 width=29)
    Index Cond: (customer_id = 123456)
```

```
1,000 lookups in one session: 1000 rows back in 37 ms (includes starting psql once). Your number will differ.
```

**Index Scan** means Postgres walks the primary-key B-tree straight to the one row. It doesn't read the other 199,999. A Delta table has no such index. Data skipping (Chapter 7) can rule out whole files, but each query still opens Parquet files and starts a Spark or SQL warehouse job. That's fine for one dashboard query and far too slow for every request in an app.

| Question | Where to ask it |
|---|---|
| "Rank and orders for restaurant 2" (one row, thousands a second) | Lakebase / Postgres |
| "Revenue by city for the last 90 days" (millions of rows, a few times an hour) | Lakehouse (SQL warehouse) |

---

## 5. The app's own writes

Lakebase is not only a read-only copy. The app can create its own normal tables and write to them, just as with any Postgres. The lab makes `app_orders` with foreign keys to the other two tables, then runs two transactions:

```
Transaction A: 2 good orders -> committed.
Transaction B: 1 good order + 1 for restaurant 99 (does not exist) ->
   ERROR:  insert or update on table "app_orders" violates foreign key constraint "app_orders_restaurant_id_fkey"
Rows in app_orders now: 2. The good order in B was rolled back too.
```

This is what an app database is for: constraints, and transactions that succeed or fail as a whole (ACID, Chapter 1). Delta tables have transactions too, but not foreign keys that are enforced, and not thousands of tiny commits a second.

> Two kinds of table live in a Lakebase database:
> - **Synced tables** are read-only. Databricks fills them from the lakehouse.
> - **Normal tables** (like `app_orders`) are the app's own. To analyse them, copy them back into Delta tables. ⚠️ VERIFY the current way to do this in the Lakebase docs. Options have included registering the database in Unity Catalog and querying it, and Lakeflow Connect.

---

## 6. Branches: a database per pull request

A developer working on PR #42 wants to add an `is_featured` column. Testing that migration on the real database is risky. Testing it on an empty database proves little. What they want is **a copy of production they can break**.

The lab makes that copy with plain Postgres:

```
CREATE DATABASE foodrun_app_lab23_pr42 TEMPLATE foodrun_app_lab23: 203 ms
  main size: 24 MB, branch size: 24 MB  <- a full copy of every file

On the branch, PR #42's migration adds is_featured and marks the top 2:
  name              rank  is_featured
  ----------------  ----  -----------
  Biryani Junction  1     t
  Slice Street      2     t
  Udupi Upahar      3     f

Main still has the old columns: restaurant_id, restaurant_name, cuisine, city, orders, revenue, rank, synced_at
```

The branch changed and main didn't. But `TEMPLATE` copied all 24 MB. At 2 TB, that copy would take a long time and double the storage bill.

A **Lakebase branch** is **copy-on-write**. The new branch starts by pointing at main's data pages. Only pages the branch changes get written again. So a 2 TB database branches in seconds, and it costs only the pages that differ.

```
            main:   [p1][p2][p3][p4][p5] ...
                      │   │   │   │   │
  branch pr42:      ──┘ ──┘ [p3'] ──┘ ──┘      only p3 was changed, so only p3 is stored twice
```

How teams use it:
1. CI opens a branch for each pull request, runs the migrations and tests against real-shaped data, then deletes the branch.
2. Before a risky change in production, take a branch as a fast undo point.
3. Branch from a **point in time** to look at data as it was before a bad deploy. ⚠️ VERIFY how far back this goes on your plan.

> Real data copied to a dev branch is still real data. Customer phone numbers on a PR branch are a privacy problem (Chapter 20). Mask or drop sensitive columns on the branch, or keep those columns out of the database.

---

## 7. The same steps on real Lakebase (NOT RUN)

These steps were written from the Databricks docs. They have **not been run** on a workspace for this course. Menus and names change often, so follow the current docs where they differ. ⚠️ VERIFY each one.

| Step | Where | What you do |
|---|---|---|
| 1. Create the database | Workspace → **Compute** → **Lakebase** (older docs: Database instances) | New instance `foodrun-app`. Pick the smallest size for practice |
| 2. Register in Unity Catalog | The instance page → **Register in Unity Catalog**, or a database catalog | The Postgres database appears as a catalog, so grants and lineage work as in lesson 12 |
| 3. Turn on Change Data Feed | SQL editor | `ALTER TABLE foodrun.gold.restaurant_leaderboard SET TBLPROPERTIES (delta.enableChangeDataFeed = true);` |
| 4. Create the synced table | Catalog Explorer → the gold table → **Create** → **Synced table** | Target: the Lakebase catalog. Primary key: `restaurant_name` (the gold table has no id). Mode: **Triggered** |
| 5. Run the sync on a schedule | Lakeflow Jobs (lesson 14) | Add a task after the gold task so the app sees new ranks right after each gold run |
| 6. Connect the app | Instance page → **Connection details** | Host, port 5432, database name. Log in with a Databricks OAuth token (it expires, so the app refreshes it) or a Postgres role |
| 7. Branch for a PR | Instance page → **Branches**, the CLI, or the API | One branch per PR in CI. Delete it when the PR closes |

A connection from your laptop looks like any Postgres connection:

```bash
# NOT RUN. Copy the real values from the instance's Connection details.
PGPASSWORD="$DATABRICKS_OAUTH_TOKEN" psql \
  "host=<instance-host> port=5432 dbname=databricks_postgres user=<you@company.com> sslmode=require"
```

---

## 8. Should FoodRun move the rider app's Postgres to Lakebase?

Lesson 22's Try-it asked for a one-paragraph ADR on this. Here are the questions to answer first:

| Question | Why it matters |
|---|---|
| Is Lakebase available in our cloud **region**, and is it GA there? | Preview features have weaker support terms |
| What do we pay for (compute units, storage, sync pipelines), and what does idle cost? | Continuous sync and always-on compute add up |
| What latency and connection count does the rider app need? | Check them against Lakebase's limits before moving |
| Which Postgres extensions does the app use (PostGIS for rider locations?) | Only some extensions are supported ⚠️ VERIFY the list |
| How do we fail over, and what are the backup and restore guarantees? | The rider app is customer-facing |
| Can Terraform or bundles (lesson 16) create instances, synced tables and branches? | Click-ops in production doesn't survive audits |

A sensible first step: keep the rider app where it is. Move one **read-only feature table** (like `restaurant_features`) to a synced table, measure it for a month, then decide.

---

## Try it
1. Run the lab with `--keep`, open `psql -d foodrun_app_lab23`, and drop the primary key: `ALTER TABLE customer_features DROP CONSTRAINT customer_features_pkey CASCADE;` (`CASCADE` is needed because `app_orders` has a foreign key that uses it). Run the `EXPLAIN` again. What replaces the Index Scan, and why would a synced table refuse a source with no key?
2. In step 3, the gold table changed 2 of 6 rows. Remove the `WHERE ... IS DISTINCT FROM` line and run it again. How many rows does `RETURNING` list now, and why does that matter for a 50-million-row table?
3. Which sync mode would you pick for each, and why? (a) restaurant opening hours, changed a few times a week; (b) rider ETA estimates, refreshed every 30 seconds; (c) a 10,000-row city list rebuilt in full every night.
4. Design a CI job for a FoodRun pull request that changes the app's database schema. Use a branch. List the steps from "PR opened" to "PR merged".

Solutions: [19-solutions.md](19-solutions.md#23-lakebase).

---

**Next chapter:** [Chapter 7: Lakehouse, Delta Lake & File Formats](../chapter-07-lakehouse-delta-lake/README.md)
