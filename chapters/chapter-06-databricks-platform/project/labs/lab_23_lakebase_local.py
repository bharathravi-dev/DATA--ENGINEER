"""Lab 23: Lakebase ideas on a local Postgres.

Lakebase is Databricks' serverless Postgres. You can't run Lakebase on a laptop,
but almost everything an app does with it is plain Postgres. This lab runs the
same steps on your own Postgres so you can see them happen:

  1. make an app database
  2. "synced table", snapshot mode: copy a gold table into Postgres (TRUNCATE + load)
  3. "synced table", triggered mode: upsert only the rows that changed
  4. point lookups: why the app reads from Postgres and not from the lake
  5. OLTP writes: a transaction that fails as a whole
  6. a branch: copy the database, change the copy, main is untouched
  7. clean up

Needs: Postgres 14+ and the `psql` command. No Python packages, no Spark.
It uses the default connection (local socket, your OS user). To point it
somewhere else, set PGHOST / PGPORT / PGUSER / PGPASSWORD before running.

    python3 labs/lab_23_lakebase_local.py | tee results/labs/lab_23_lakebase_local.txt

Add --keep to skip step 7, so you can open the databases afterwards:

    python3 labs/lab_23_lakebase_local.py --keep
    psql -d foodrun_app_lab23
"""
import csv
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]          # project/
RESTAURANTS_CSV = HERE / "data" / "reference" / "restaurants.csv"

APP_DB = "foodrun_app_lab23"
BRANCH_DB = "foodrun_app_lab23_pr42"

# The gold table restaurant_leaderboard, copied from results/run_output.txt
# (the real output of ./run_local.sh). In Databricks a synced table would read
# it straight from Unity Catalog.
GOLD_LEADERBOARD = {
    # restaurant_name: (orders, revenue, rank)
    "Biryani Junction": (566, 328361, 1),
    "Slice Street": (448, 323968, 2),
    "Punjab Dhaba": (390, 195488, 3),
    "Udupi Upahar": (652, 159056, 4),
    "Green Bowl": (226, 94282, 5),
    "Chennai Tiffins": (351, 74571, 6),
}


class SqlError(Exception):
    pass


def psql(sql, db=APP_DB):
    """Run SQL with psql and return the rows as lists of strings."""
    cmd = ["psql", "-X", "-q", "-A", "-t", "-F", "|",
           "-v", "ON_ERROR_STOP=1", "-d", db]
    res = subprocess.run(cmd, input=sql, capture_output=True, text=True)
    if res.returncode != 0:
        # keep only the first ERROR line: that's the part worth reading
        msg = next((l for l in res.stderr.splitlines() if "ERROR" in l),
                   res.stderr.strip())
        raise SqlError(msg.replace("psql:<stdin>:", "").strip())
    return [line.split("|") for line in res.stdout.splitlines() if line]


def show(sql, db=APP_DB, header=None):
    rows = psql(sql, db)
    if header:
        rows = [header] + rows
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    for n, r in enumerate(rows):
        print(("  " + "  ".join(c.ljust(w) for c, w in zip(r, widths))).rstrip())
        if header and n == 0:
            print("  " + "  ".join("-" * w for w in widths))


def q(s):
    return "'" + s.replace("'", "''") + "'"


def title(t):
    print()
    print("=" * 70)
    print(t)
    print("=" * 70)


def preflight():
    if shutil.which("psql") is None:
        print("psql was not found. Install Postgres first, for example:")
        print("  macOS:  brew install postgresql@18 && brew services start postgresql@18")
        print("  Linux:  sudo apt install postgresql postgresql-client")
        print("Then run this lab again.")
        sys.exit(0)
    try:
        version = psql("SHOW server_version;", db="postgres")[0][0]
    except SqlError as e:
        print("Could not connect to Postgres:", e)
        print("Start the server (macOS: brew services start postgresql@18) or set")
        print("PGHOST / PGPORT / PGUSER / PGPASSWORD, then run this lab again.")
        sys.exit(0)
    print(f"Connected to Postgres {version.split()[0]}"
          f" (host: {os.environ.get('PGHOST', 'local socket')})")


def step1_create_db():
    title("1. Make the app database")
    for db in (BRANCH_DB, APP_DB):
        psql(f"DROP DATABASE IF EXISTS {db};", db="postgres")
    psql(f"CREATE DATABASE {APP_DB};", db="postgres")
    psql("""
        CREATE TABLE restaurant_features (
            restaurant_id   int PRIMARY KEY,
            restaurant_name text NOT NULL,
            cuisine         text NOT NULL,
            city            text NOT NULL,
            orders          int  NOT NULL,
            revenue         int  NOT NULL,
            rank            int  NOT NULL,
            synced_at       timestamptz NOT NULL DEFAULT now()
        );
    """)
    print(f"Created database {APP_DB} with an empty table restaurant_features.")
    print("In Lakebase: create a database instance, then a synced table that")
    print("targets it. Nobody writes CREATE TABLE by hand for a synced table.")


def gold_rows():
    with open(RESTAURANTS_CSV) as f:
        for r in csv.DictReader(f):
            orders, revenue, rank = GOLD_LEADERBOARD[r["restaurant_name"]]
            yield (int(r["restaurant_id"]), r["restaurant_name"], r["cuisine"],
                   r["city"], orders, revenue, rank)


def values_sql(rows):
    return ",\n".join(
        f"({rid}, {q(name)}, {q(cui)}, {q(city)}, {o}, {rev}, {rk})"
        for rid, name, cui, city, o, rev, rk in rows)


def step2_snapshot_sync():
    title("2. Synced table, SNAPSHOT mode: replace everything")
    rows = list(gold_rows())
    psql(f"""
        BEGIN;
        TRUNCATE restaurant_features;
        INSERT INTO restaurant_features
            (restaurant_id, restaurant_name, cuisine, city, orders, revenue, rank)
        VALUES {values_sql(rows)};
        COMMIT;
    """)
    print(f"Loaded {len(rows)} rows from gold.restaurant_leaderboard"
          " in ONE transaction (TRUNCATE + INSERT).")
    print("An app reading during the load sees the old rows or the new rows, never half.\n")
    show("SELECT restaurant_id, restaurant_name, city, orders, revenue, rank"
         " FROM restaurant_features ORDER BY rank;",
         header=["id", "name", "city", "orders", "revenue", "rank"])


def step3_triggered_sync():
    title("3. Synced table, TRIGGERED mode: upsert only what changed")
    # Next day's gold run: Udupi Upahar had a busy day and overtook Punjab Dhaba.
    changed = dict(GOLD_LEADERBOARD)
    changed["Udupi Upahar"] = (731, 201500, 3)
    changed["Punjab Dhaba"] = (402, 199950, 4)
    new_rows = []
    with open(RESTAURANTS_CSV) as f:
        for r in csv.DictReader(f):
            o, rev, rk = changed[r["restaurant_name"]]
            new_rows.append((int(r["restaurant_id"]), r["restaurant_name"],
                             r["cuisine"], r["city"], o, rev, rk))
    out = psql(f"""
        INSERT INTO restaurant_features AS t
            (restaurant_id, restaurant_name, cuisine, city, orders, revenue, rank)
        VALUES {values_sql(new_rows)}
        ON CONFLICT (restaurant_id) DO UPDATE
            SET orders = EXCLUDED.orders,
                revenue = EXCLUDED.revenue,
                rank = EXCLUDED.rank,
                synced_at = now()
            WHERE (t.orders, t.revenue, t.rank)
                  IS DISTINCT FROM (EXCLUDED.orders, EXCLUDED.revenue, EXCLUDED.rank)
        RETURNING restaurant_name;
    """)
    print(f"Sent {len(new_rows)} rows; Postgres changed {len(out)}:"
          f" {', '.join(r[0] for r in out)}")
    print("The WHERE ... IS DISTINCT FROM skips rows that did not change,")
    print("so unchanged rows are not rewritten.\n")
    show("SELECT restaurant_name, orders, revenue, rank FROM restaurant_features"
         " ORDER BY rank;", header=["name", "orders", "revenue", "rank"])


def step4_point_lookups():
    title("4. Point lookups: the reason an app wants Postgres")
    psql("""
        CREATE TABLE customer_features (
            customer_id     int PRIMARY KEY,
            city            text NOT NULL,
            orders_90d      int  NOT NULL,
            avg_basket      int  NOT NULL,
            favourite_cuisine text NOT NULL
        );
        INSERT INTO customer_features
        SELECT g,
               (ARRAY['Hyderabad','Bangalore','Mumbai','Chennai'])[1 + g % 4],
               g % 37,
               150 + (g * 7919) % 600,
               (ARRAY['Biryani','South Indian','North Indian','Pizza','Salads'])[1 + g % 5]
        FROM generate_series(1, 200000) AS g;
        ANALYZE customer_features;
    """)
    print("Loaded 200,000 customers into customer_features (made-up, deterministic).\n")
    print("EXPLAIN for one customer (what the app asks on every screen load):")
    for (line,) in psql("EXPLAIN SELECT * FROM customer_features WHERE customer_id = 123456;"):
        print("  " + line)
    lookups = "\n".join(
        f"SELECT orders_90d, favourite_cuisine FROM customer_features WHERE customer_id = {(i * 7919) % 200000 + 1};"
        for i in range(1000))
    t0 = time.perf_counter()
    rows = psql(lookups)
    ms = (time.perf_counter() - t0) * 1000
    print(f"\n1,000 lookups in one session: {len(rows)} rows back in {ms:.0f} ms"
          " (includes starting psql once). Your number will differ.")
    print("A lake table answers the same question by opening Parquet files:")
    print("fine for a dashboard, too slow and too costly for every app request.")


def step5_oltp_writes():
    title("5. OLTP writes: all or nothing")
    psql("""
        CREATE TABLE app_orders (
            order_id      bigserial PRIMARY KEY,
            customer_id   int NOT NULL REFERENCES customer_features,
            restaurant_id int NOT NULL REFERENCES restaurant_features,
            amount        int NOT NULL CHECK (amount > 0),
            placed_at     timestamptz NOT NULL DEFAULT now()
        );
    """)
    psql("""
        BEGIN;
        INSERT INTO app_orders (customer_id, restaurant_id, amount) VALUES (101, 1, 420);
        INSERT INTO app_orders (customer_id, restaurant_id, amount) VALUES (102, 4, 610);
        COMMIT;
    """)
    print("Transaction A: 2 good orders -> committed.")
    try:
        psql("""
            BEGIN;
            INSERT INTO app_orders (customer_id, restaurant_id, amount) VALUES (103, 2, 300);
            INSERT INTO app_orders (customer_id, restaurant_id, amount) VALUES (104, 99, 250);
            COMMIT;
        """)
    except SqlError as e:
        print("Transaction B: 1 good order + 1 for restaurant 99 (does not exist) ->")
        print("  ", e)
    n = psql("SELECT count(*) FROM app_orders;")[0][0]
    print(f"Rows in app_orders now: {n}. The good order in B was rolled back too.")
    print("These rows are the app's own data. In Lakebase you would also copy them")
    print("into the lakehouse (Delta tables) so analysts can query them.")


def db_size(db):
    return psql(f"SELECT pg_size_pretty(pg_database_size('{db}'));", db="postgres")[0][0]


def step6_branch():
    title("6. A branch for pull request #42")
    t0 = time.perf_counter()
    psql(f"CREATE DATABASE {BRANCH_DB} TEMPLATE {APP_DB};", db="postgres")
    ms = (time.perf_counter() - t0) * 1000
    print(f"CREATE DATABASE {BRANCH_DB} TEMPLATE {APP_DB}: {ms:.0f} ms")
    print(f"  main size: {db_size(APP_DB)}, branch size: {db_size(BRANCH_DB)}"
          "  <- a full copy of every file")
    psql("""
        ALTER TABLE restaurant_features ADD COLUMN is_featured boolean NOT NULL DEFAULT false;
        UPDATE restaurant_features SET is_featured = true WHERE rank <= 2;
    """, db=BRANCH_DB)
    print("\nOn the branch, PR #42's migration adds is_featured and marks the top 2:")
    show("SELECT restaurant_name, rank, is_featured FROM restaurant_features"
         " ORDER BY rank LIMIT 3;", db=BRANCH_DB, header=["name", "rank", "is_featured"])
    cols = psql("SELECT column_name FROM information_schema.columns"
                " WHERE table_name = 'restaurant_features' ORDER BY ordinal_position;")
    print("\nMain still has the old columns:", ", ".join(c[0] for c in cols))
    print("\nLakebase branches are copy-on-write: the branch shares main's pages")
    print("until it changes them, so even a large database branches in seconds.")
    print("A local TEMPLATE copy shows the idea, but it copies everything.")


def step7_cleanup():
    title("7. Clean up")
    for db in (BRANCH_DB, APP_DB):
        psql(f"DROP DATABASE IF EXISTS {db};", db="postgres")
    print(f"Dropped {BRANCH_DB} (the PR was merged) and {APP_DB}.")


def main():
    preflight()
    step1_create_db()
    step2_snapshot_sync()
    step3_triggered_sync()
    step4_point_lookups()
    step5_oltp_writes()
    step6_branch()
    if "--keep" in sys.argv[1:]:
        title("7. Clean up (skipped: --keep)")
        print(f"Kept {APP_DB} and {BRANCH_DB}. Open one with: psql -d {APP_DB}")
        print(f"Drop them later with: dropdb {BRANCH_DB} && dropdb {APP_DB}")
    else:
        step7_cleanup()
    print("\nDone.")


if __name__ == "__main__":
    main()
