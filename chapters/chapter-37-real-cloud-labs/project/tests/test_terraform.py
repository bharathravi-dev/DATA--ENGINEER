"""terraform fmt -check on every module; validate too when a provider mirror is configured
(TF_CLI_CONFIG_FILE pointing at a filesystem_mirror, see tools/tf_check.sh)."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TF = shutil.which("terraform") or os.environ.get("TERRAFORM_BIN")
MODULES = ["aws/terraform", "azure/terraform", "gcp/terraform"]

pytestmark = pytest.mark.skipif(not TF, reason="terraform not installed")


@pytest.mark.parametrize("module", MODULES)
def test_fmt(module):
    r = subprocess.run([TF, "fmt", "-check", "-recursive"], cwd=ROOT / module, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


@pytest.mark.skipif(not os.environ.get("TF_CLI_CONFIG_FILE"), reason="no provider mirror configured")
@pytest.mark.parametrize("module", MODULES)
def test_validate(module):
    d = ROOT / module
    subprocess.run([TF, "init", "-backend=false", "-input=false"], cwd=d, check=True, capture_output=True)
    r = subprocess.run([TF, "validate", "-no-color"], cwd=d, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
