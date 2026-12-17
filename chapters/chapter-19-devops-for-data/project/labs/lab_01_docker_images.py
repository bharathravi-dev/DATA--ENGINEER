"""Lab 01: Docker images for a data job. Build the same app with a naive Dockerfile and with a production one
(multi-stage, slim base, non-root, no build leftovers), compare, run the container with configuration from the
environment and data from a mounted volume, and watch the layer cache."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import APP, WORK, build_args, sh  # noqa: E402

print("== 1. build the naive image (python:3.12 full, copies everything, runs as root) ==")
sh(["docker", "build", *build_args(), "-q", "-f", str(APP.parent / "labs/docker/Dockerfile.naive"), "-t", "foodrun-etl:naive", str(APP)],
   quiet_cmd=True)
print("== 2. build the production image (app/Dockerfile) ==")
sh(["docker", "build", *build_args(), "-q", "-t", "foodrun-etl:1.0.0", str(APP)], quiet_cmd=True)

print("\n== 3. compare ==")
for tag in ["naive", "1.0.0"]:
    _, size = sh(["docker", "image", "inspect", f"foodrun-etl:{tag}", "--format", "{{.Size}}"], show=False)
    _, user = sh(["docker", "run", "--rm", "--entrypoint", "id", f"foodrun-etl:{tag}", "-un"], show=False)
    _, gcc = sh(["docker", "run", "--rm", "--entrypoint", "sh", f"foodrun-etl:{tag}", "-c",
                 "command -v gcc >/dev/null && echo yes || echo no"], show=False)
    _, src = sh(["docker", "run", "--rm", "--entrypoint", "sh", f"foodrun-etl:{tag}", "-c",
                 "find /app -type f 2>/dev/null | wc -l"], show=False)
    print(f"    foodrun-etl:{tag:6s} size {int(size) / 1e6:6.0f} MB   runs as {user:5s}  gcc inside: {gcc:3s}"
          f"  build-context files in /app: {src}")
print("    The naive image ships a compiler toolchain (a bigger attack surface), source and build files, and runs as root.")
print("    .dockerignore already kept tests, caches and .git out of both builds.")

print("\n== 4. run it: data via a mounted volume, configuration via environment variables ==")
data = WORK / "data"
data.mkdir(exist_ok=True)
(data / "orders_2026-03-01.csv").write_text(
    "order_id,city,amount,status,ordered_at\n1,Pune,100.50,delivered,2026-03-01T10:00:00\n"
    "2,Pune,49.50,delivered,2026-03-01T11:00:00\n3,Delhi,70,delivered,2026-03-01T12:00:00\n")
sh(["docker", "run", "--rm", "-v", f"{data}:/data:ro", "-e", "FOODRUN_ENV=lab", "foodrun-etl:1.0.0",
    "--input", "/data/orders_2026-03-01.csv", "--dry-run"])
print("    exit code 0; the same image runs in dev, CI and prod, only the env vars and mounts change.")

print("\n== 5. layer cache: change only application code and rebuild ==")
init = APP / "src/foodrun_etl/__init__.py"
orig = init.read_text()
try:
    init.write_text(orig + "\n# touched by lab 01\n")
    _, out = sh(["docker", "build", *build_args(), "--progress", "plain", "-t", "foodrun-etl:cache-test", str(APP)], show=False)
    cached = [l for l in out.splitlines() if "CACHED" in l]
    print(f"    steps reused from cache: {len(cached)}; steps re-run: the COPY src layer and everything after it")
finally:
    init.write_text(orig)
print("    Order Dockerfile steps from least to most frequently changing (base, OS packages, dependencies, code)")
print("    so a code change doesn't reinstall everything. Here dependencies are built with the code into wheels;")
print("    in bigger projects COPY a requirements/lock file first and install dependencies in their own layer.")
sh(["docker", "image", "rm", "foodrun-etl:cache-test"], show=False, check=False)
