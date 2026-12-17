"""Chapter 19 mini project: a local release pipeline for the FoodRun ETL, stage by stage, the way CI/CD runs it.

  1. lint + unit tests           ruff, pytest
  2. build                       Docker image tagged with version + content hash (immutable tags)
  3. integration test            compose: Postgres + the image as a job + pytest integration
  4. security gates              non-root image, no secrets in the repo, Kubernetes policy, bundle renders
  5. deploy dev                  terraform plan + apply (emulated AWS), smoke test
  6. promote to prod             plan; apply only with an approval (APPROVE_PROD=yes)
  7. rerun                       same inputs -> same image tag, no infrastructure changes

Run: python release.py            (stops at the prod approval gate)
     APPROVE_PROD=yes python release.py
"""
import hashlib
import os
import re
import sys
import time

from common import APP, HERE, TF_DIR, WORK, boto, build_args, reset_cloud, sh, tf

RESULTS = []


def stage(name):
    def deco(fn):
        def run(*a, **k):
            print(f"\n######## {name}")
            t0 = time.time()
            try:
                out = fn(*a, **k)
                RESULTS.append((name, "passed", time.time() - t0, out or ""))
                return out
            except SystemExit as e:
                RESULTS.append((name, "FAILED", time.time() - t0, str(e)))
                summary()
                sys.exit(1)
        return run
    return deco


def content_tag():
    h = hashlib.sha256()
    for f in sorted(list((APP / "src").rglob("*.py")) + [APP / "pyproject.toml", APP / "Dockerfile"]):
        h.update(f.read_bytes())
    version = re.search(r'version = "([^"]+)"', (APP / "pyproject.toml").read_text()).group(1)
    return f"{version}-{h.hexdigest()[:10]}"


@stage("1. lint + unit tests")
def lint_test():
    sh("ruff check . && ruff format --check .", cwd=APP, tail=2)
    sh([sys.executable, "-m", "pytest", "-q", "-m", "not integration", "-p", "no:cacheprovider"], cwd=APP, tail=1)


@stage("2. build image")
def build():
    tag = content_tag()
    sh(["docker", "build", *build_args(), "-q", "-t", f"foodrun-etl:{tag}", str(APP)], tail=1)
    _, digest = sh(["docker", "image", "inspect", f"foodrun-etl:{tag}", "--format", "{{.Id}}"], show=False)
    print(f"  tag foodrun-etl:{tag}  id {digest[:19]}")
    return tag


@stage("3. integration test (compose)")
def integration(tag):
    C = ["docker", "compose", "-f", str(HERE / "compose/docker-compose.yml")]
    env = {"ETL_TAG": tag}
    (WORK / "pg_password.txt").write_text("local-dev-only")
    data = WORK / "data"
    data.mkdir(exist_ok=True)
    (data / "orders_2026-03-01.csv").write_text(
        "order_id,city,amount,status,ordered_at\n1,Pune,100.50,delivered,2026-03-01T10:00:00\n"
        "2,Pune,49.50,delivered,2026-03-01T11:00:00\n3,Delhi,70,delivered,2026-03-01T12:00:00\n")
    try:
        sh(C + ["up", "-d", "--wait", "postgres"], env=env, show=False)
        sh(C + ["--profile", "test", "run", "--rm", "tests"], env=env, grep=["passed", "failed"])
        sh(C + ["--profile", "job", "run", "--rm", "etl", "--input", "/data/orders_2026-03-01.csv"], env=env, grep='"loaded"')
        _, rows = sh(C + ["exec", "-T", "postgres", "psql", "-U", "foodrun", "-d", "foodrun", "-tAc",
                          "SELECT city || '=' || revenue FROM daily_city_revenue WHERE order_date = '2026-03-01' ORDER BY city"], env=env, show=False)
        print("  warehouse after job:", rows.split())
        if rows.split() != ["Delhi=70.00", "Pune=150.00"]:
            raise SystemExit("unexpected warehouse content")
    finally:
        sh(C + ["down", "-v"], env=env, show=False, check=False)


@stage("4. security gates")
def security(tag):
    _, user = sh(["docker", "run", "--rm", "--entrypoint", "id", f"foodrun-etl:{tag}", "-u"], show=False)
    print(f"  image user id: {user} (must not be 0)")
    if user.strip() == "0":
        raise SystemExit("image runs as root")
    pattern = re.compile(r"(AKIA[0-9A-Z]{16}|-----BEGIN (RSA |EC )?PRIVATE KEY-----|password\s*=\s*['\"][^'\"]{6,})", re.I)
    hits = []
    for f in HERE.rglob("*"):
        if f.is_file() and "work" not in f.parts and ".terraform" not in f.parts and f.suffix in {".py", ".yml", ".yaml", ".tf", ".toml", ".json", ".sh"}:
            for i, line in enumerate(f.read_text(errors="ignore").splitlines(), 1):
                if pattern.search(line) and "noqa: secret" not in line:
                    hits.append(f"{f.relative_to(HERE)}:{i}")
    print(f"  secret scan: {len(hits)} findings {hits}")
    if hits:
        raise SystemExit("secrets found")
    sh([sys.executable, str(HERE / "k8s_policy.py"), str(HERE / "k8s/foodrun-etl.yaml")], tail=1)
    from bundle_render import render
    print("  bundle renders for:", [render(HERE / "bundle", t)["target"] for t in ("dev", "prod")])


@stage("5. deploy dev + smoke test")
def deploy_dev():
    tf("fmt", "-check", "-recursive", where=".", show=False)
    for env in ["dev", "prod"]:
        tf("init", "-input=false", "-reconfigure", "-backend-config=../../local.s3.tfbackend", where=f"envs/{env}", show=False)
        tf("validate", where=f"envs/{env}", tail=1)
    code, _ = tf("plan", "-input=false", "-detailed-exitcode", "-out=tfplan", where="envs/dev", grep="Plan:", check=False)
    if code == 2:
        tf("apply", "-input=false", "tfplan", where="envs/dev", grep="Apply complete")
        tf("apply", "-input=false", "-auto-approve", where="envs/dev", show=False)   # emulator tag gap (lab 06)
    s3 = boto("s3")
    v = s3.get_bucket_versioning(Bucket="foodrun-lake-dev").get("Status")
    s3.put_object(Bucket="foodrun-lake-dev", Key="raw/smoke/ok.txt", Body=b"ok")
    print(f"  smoke test: bucket versioning {v}, write ok, glue db",
          [d["Name"] for d in boto("glue").get_databases()["DatabaseList"] if d["Name"].endswith("_dev")])


@stage("6. promote to prod")
def promote():
    code, _ = tf("plan", "-input=false", "-detailed-exitcode", "-out=tfplan", where="envs/prod", grep="Plan:", check=False)
    if code == 0:
        return "prod already up to date"
    if os.environ.get("APPROVE_PROD") != "yes":
        print("  waiting for approval: re-run with APPROVE_PROD=yes (in GitHub: a required reviewer on the prod environment)")
        return "WAITING FOR APPROVAL"
    tf("apply", "-input=false", "tfplan", where="envs/prod", grep="Apply complete")
    tf("apply", "-input=false", "-auto-approve", where="envs/prod", show=False)
    return "prod applied"


@stage("7. rerun: nothing changes")
def rerun(tag):
    again = content_tag()
    codes = [tf("plan", "-input=false", "-detailed-exitcode", where=f"envs/{e}", show=False, check=False)[0] for e in ("dev", "prod")]
    print(f"  image tag again: {again} (same: {again == tag}); terraform plan exit codes dev/prod: {codes} (0 = no changes)")
    if again != tag or codes[0] != 0:
        raise SystemExit("not reproducible")


def summary():
    print("\n######## summary")
    for name, status, secs, note in RESULTS:
        print(f"  {name:32s} {status:7s} {secs:6.1f}s  {note}")


if __name__ == "__main__":
    if "--fresh" in sys.argv:
        reset_cloud()
        tf("init", "-input=false", where="bootstrap", show=False)
        tf("apply", "-auto-approve", "-input=false", where="bootstrap", show=False)
    lint_test()
    tag = build()
    integration(tag)
    security(tag)
    deploy_dev()
    promote()
    rerun(tag)
    summary()
    assert TF_DIR
