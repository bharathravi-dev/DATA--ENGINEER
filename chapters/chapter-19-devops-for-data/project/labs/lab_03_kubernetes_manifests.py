"""Lab 03: Kubernetes for data jobs (awareness level). Generate manifests with kubectl (offline), read a
production-style CronJob, and run policy checks that catch the common mistakes before they reach a cluster.
⚠️ NOT RUN on a cluster: the lab machine can't run nested containers. Try it on your Mac with kind, minikube or
Docker Desktop's Kubernetes: kubectl apply -f k8s/foodrun-etl.yaml"""
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import HERE, sh  # noqa: E402

KUBECTL = os.environ.get("KUBECTL") or shutil.which("kubectl") or "/home/user/tools/kubectl"
env = {"KUBECONFIG": os.devnull}

print("== 1. kubectl can generate manifests without a cluster (a quick way to get the YAML right) ==")
sh([KUBECTL, "create", "job", "foodrun-etl-manual", "--image=foodrun-etl:1.0.0", "--dry-run=client", "-o", "yaml",
    "--", "foodrun-etl", "--input", "/data/orders.csv"], env=env)
sh([KUBECTL, "create", "cronjob", "foodrun-etl-nightly", "--image=foodrun-etl:1.0.0", "--schedule=30 2 * * *",
    "--dry-run=client", "-o", "name"], env=env)

print("\n== 2. the production manifest: objects in k8s/foodrun-etl.yaml ==")
import yaml  # noqa: E402
for d in yaml.safe_load_all((HERE / "k8s/foodrun-etl.yaml").read_text()):
    print(f"    {d['apiVersion']:10s} {d['kind']:10s} {d['metadata'].get('namespace', '-'):13s} {d['metadata']['name']}")
print("    (kubectl apply --dry-run=client still needs a cluster for API discovery; with one, add --dry-run=server")
print("    to validate against the real schema and admission policies without creating anything)")

print("\n== 3. policy checks (what Kyverno / OPA Gatekeeper / conftest enforce in CI or at admission) ==")
sh([sys.executable, str(HERE / "k8s_policy.py"), str(HERE / "k8s/foodrun-etl.yaml"), str(HERE / "k8s/bad-job.yaml")], check=False)
print("""
Kubernetes objects a data engineer meets:
  Pod (one or more containers) < Deployment (long-running, replicas, rolling updates) | Job (run to completion)
  | CronJob (Jobs on a schedule) ; Service (stable network name) ; ConfigMap / Secret (configuration) ;
  PersistentVolumeClaim (storage) ; ServiceAccount (identity, bound to a cloud role via IRSA / workload identity)
Data tools that run on Kubernetes: Spark (spark-submit --master k8s://, Spark Operator), Airflow KubernetesExecutor
and KubernetesPodOperator, Kafka (Strimzi), Flink operator, Trino. Managed: EKS, AKS, GKE.""")
