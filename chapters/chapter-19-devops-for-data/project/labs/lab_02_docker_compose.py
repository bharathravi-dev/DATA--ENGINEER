"""Lab 02: docker compose for a local data stack. Postgres with a healthcheck, a named volume and a secret file;
the ETL image run as a one-off job against it; integration tests in a container on the same network; and the
idempotency of the job checked from outside."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import HERE, WORK, sh  # noqa: E402

C = ["docker", "compose", "-f", str(HERE / "compose/docker-compose.yml")]
(WORK / "pg_password.txt").write_text("local-dev-only")
data = WORK / "data"
data.mkdir(exist_ok=True)
(data / "orders_2026-03-01.csv").write_text(
    "order_id,city,amount,status,ordered_at\n1,Pune,100.50,delivered,2026-03-01T10:00:00\n"
    "2,Pune,49.50,delivered,2026-03-01T11:00:00\n3,Delhi,70,delivered,2026-03-01T12:00:00\n"
    "4,Delhi,30,cancelled,2026-03-01T12:30:00\n")
# wheels for the test container (so it installs without internet; CI would just pip install)
(WORK / "wheels").mkdir(exist_ok=True)
sh([sys.executable, "-m", "pip", "download", "-q", "-d", str(WORK / "wheels"), "--only-binary", ":all:",
    "--python-version", "3.12", "--platform", "manylinux_2_28_x86_64", "--platform", "manylinux2014_x86_64",
    "psycopg[binary]", "pytest", "typing-extensions"], show=False)

print("== 1. start Postgres and wait for the healthcheck ==")
sh(C + ["down", "-v", "--remove-orphans"], show=False, check=False)
sh(C + ["up", "-d", "--wait", "postgres"], tail=3)
sh(C + ["ps", "--format", "table {{.Service}}\t{{.Status}}"])

print("\n== 2. run the ETL image as a one-off job (twice: the upsert makes it idempotent) ==")
for _ in range(2):
    sh(C + ["--profile", "job", "run", "--rm", "etl", "--input", "/data/orders_2026-03-01.csv"], grep='"event"')
_, out = sh(C + ["exec", "-T", "postgres", "psql", "-U", "foodrun", "-d", "foodrun", "-c",
               "SELECT order_date, city, orders, revenue FROM daily_city_revenue ORDER BY city"])

print("\n== 3. integration tests in a container on the compose network ==")
sh(C + ["--profile", "test", "run", "--rm", "tests"], grep=["passed", "failed", "skipped"])

print("\n== 4. the named volume keeps data across container restarts ==")
sh(C + ["restart", "postgres"], show=False)
sh(C + ["up", "-d", "--wait", "postgres"], show=False)
_, n = sh(C + ["exec", "-T", "postgres", "psql", "-U", "foodrun", "-d", "foodrun", "-tAc", "SELECT count(*) FROM daily_city_revenue"],
          show=False)
print("    rows after restart:", n.strip().splitlines()[-1])
print("    (the integration test dropped and recreated the table, so it now holds the test's 2 rows)")

print("\n== 5. clean up: down -v removes containers, the network and the volume ==")
sh(C + ["down", "-v"], tail=2)
