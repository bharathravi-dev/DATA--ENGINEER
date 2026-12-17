"""Chapter 19 tooling tests: Kubernetes policy checks, bundle rendering, and the workflow structure."""
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from bundle_render import merge, render  # noqa: E402
from k8s_policy import check  # noqa: E402


def docs(name):
    return [d for d in yaml.safe_load_all((HERE / "k8s" / name).read_text()) if d]


def test_good_manifest_passes_policy():
    assert all(not check(d)[1] for d in docs("foodrun-etl.yaml"))


def test_bad_job_fails_every_rule():
    problems = " ".join(check(docs("bad-job.yaml")[0])[1])
    for word in ["not pinned", "requests/limits", "root", "literal secret"]:
        assert word in problems


def test_keyed_list_merge_keeps_base_fields():
    base = {"job_clusters": [{"job_cluster_key": "etl", "new_cluster": {"node": "D4", "workers": 2}}]}
    over = {"job_clusters": [{"job_cluster_key": "etl", "new_cluster": {"workers": 8}}]}
    assert merge(base, over)["job_clusters"] == [{"job_cluster_key": "etl", "new_cluster": {"node": "D4", "workers": 8}}]


def test_bundle_targets_differ_where_expected():
    dev, prod = render(HERE / "bundle", "dev"), render(HERE / "bundle", "prod")
    jd, jp = dev["resources"]["jobs"]["foodrun_daily"], prod["resources"]["jobs"]["foodrun_daily"]
    assert jd["name"].startswith("[dev ") and jd["schedule"]["pause_status"] == "PAUSED"
    assert jp["name"] == "foodrun-daily-prod" and "pause_status" not in jp["schedule"]
    assert jp["job_clusters"][0]["new_cluster"]["num_workers"] == 8 and jd["job_clusters"][0]["new_cluster"]["num_workers"] == 2
    assert "service_principal_name" in prod["run_as"]


def test_ci_workflow_gates_build_on_tests():
    wf = yaml.safe_load((HERE / "ci/github-workflows/ci.yml").read_text())
    assert wf["jobs"]["integration"]["needs"] == "lint-test"
    assert wf["jobs"]["build-image"]["needs"] == "integration"
    assert wf["permissions"] == {"contents": "read"}
    dep = yaml.safe_load((HERE / "ci/github-workflows/deploy.yml").read_text())
    assert dep["permissions"]["id-token"] == "write"          # OIDC instead of stored cloud keys
