"""Helpers for Chapter 19 labs: run shell commands and print them like a terminal session."""
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE / "app"
WORK = HERE / "work"
WORK.mkdir(exist_ok=True)


def build_args():
    """Extra docker build flags for networks behind a TLS-intercepting proxy (set FOODRUN_BUILD_CA=/path/ca.pem)."""
    args = []
    ca = os.environ.get("FOODRUN_BUILD_CA")
    if ca:
        args += ["--secret", f"id=ca,src={ca}", "--network", "host"]
        for k in ("HTTPS_PROXY", "HTTP_PROXY"):
            if os.environ.get(k):
                args += ["--build-arg", f"{k}={os.environ[k]}"]
    return args


def sh(cmd, cwd=None, check=True, show=True, env=None, quiet_cmd=False, tail=None, grep=None):
    """Run a command (list or string). Prints '$ cmd' and the output (only lines containing `grep`, last `tail` lines)."""
    shell = isinstance(cmd, str)
    if show and not quiet_cmd:
        print("$ " + (cmd if shell else " ".join(cmd)))
    r = subprocess.run(cmd, cwd=cwd, shell=shell, capture_output=True, text=True, env={**os.environ, **(env or {})})
    out = (r.stdout + r.stderr).rstrip()
    if show and out:
        lines = out.splitlines()
        if grep:
            lines = [l for l in lines if any(g in l for g in ([grep] if isinstance(grep, str) else grep))]
        print("\n".join("  " + l for l in (lines[-tail:] if tail else lines)))
    if check and r.returncode != 0:
        raise SystemExit(f"command failed ({r.returncode})")
    return r.returncode, out

# ---------- Terraform against the local AWS emulator (moto server) ----------
TF_DIR = HERE / "terraform"
AWS_ENDPOINT = os.environ.get("AWS_ENDPOINT", "http://127.0.0.1:5000")
TF_ENV = {
    "TF_VAR_aws_endpoint": AWS_ENDPOINT, "AWS_ACCESS_KEY_ID": "testing", "AWS_SECRET_ACCESS_KEY": "testing",
    "AWS_DEFAULT_REGION": "ap-south-1", "TF_IN_AUTOMATION": "1", "CHECKPOINT_DISABLE": "1",
}
TERRAFORM = os.environ.get("TERRAFORM") or (
    "/home/user/tools/terraform" if Path("/home/user/tools/terraform").exists() else "terraform")
if Path("/home/user/tools/terraformrc").exists():                  # offline provider mirror on the lab machine
    TF_ENV["TF_CLI_CONFIG_FILE"] = "/home/user/tools/terraformrc"


def tf(*args, where="envs/dev", **kw):
    return sh([TERRAFORM, f"-chdir={TF_DIR / where}", *args, "-no-color"] if args[0] not in ("fmt",) else
              [TERRAFORM, f"-chdir={TF_DIR / where}", *args], env=TF_ENV, **kw)


def moto_up():
    import urllib.request
    try:
        urllib.request.urlopen(f"{AWS_ENDPOINT}/moto-api/", timeout=1)
    except Exception:
        log = open(WORK / "moto.log", "w")
        subprocess.Popen(["moto_server", "-H", "127.0.0.1", "-p", AWS_ENDPOINT.rsplit(":", 1)[1]], stdout=log, stderr=log,
                         start_new_session=True)
        import time
        for _ in range(30):
            try:
                urllib.request.urlopen(f"{AWS_ENDPOINT}/moto-api/", timeout=1)
                break
            except Exception:
                time.sleep(0.5)


def reset_cloud():
    """Fresh emulator + forget all local Terraform state, so labs start from nothing."""
    import shutil
    import urllib.request
    moto_up()
    urllib.request.urlopen(urllib.request.Request(f"{AWS_ENDPOINT}/moto-api/reset", method="POST")).read()
    for d in ["bootstrap", "envs/dev", "envs/prod"]:
        for f in ["terraform.tfstate", "terraform.tfstate.backup", "tfplan"]:
            (TF_DIR / d / f).unlink(missing_ok=True)
        shutil.rmtree(TF_DIR / d / ".terraform" / "terraform.tfstate", ignore_errors=True)
        (TF_DIR / d / ".terraform" / "terraform.tfstate").unlink(missing_ok=True) if (TF_DIR / d / ".terraform" / "terraform.tfstate").is_file() else None


def boto(service):
    import boto3
    return boto3.client(service, endpoint_url=AWS_ENDPOINT, region_name="ap-south-1",
                        aws_access_key_id="testing", aws_secret_access_key="testing")
