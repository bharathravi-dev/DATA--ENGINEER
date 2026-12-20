# 03: Kubernetes for Data Engineers (Awareness Level)

> You don't need to run a cluster as a data engineer, but Spark, Airflow, Kafka and Trino increasingly run on one, and you'll read and review manifests. This lesson covers the objects you meet, the CronJob that runs FoodRun's ETL nightly, and the policy rules that catch unsafe manifests in CI.

## What you'll learn
- Cluster, node, pod, and the objects: Deployment, Job, CronJob, Service, ConfigMap, Secret, PVC, ServiceAccount
- Requests and limits, security context, image pinning
- Generating and checking manifests without a cluster
- How Spark and Airflow use Kubernetes

**Lab:** [project/labs/lab_03_kubernetes_manifests.py](project/labs/lab_03_kubernetes_manifests.py) · output [results/labs/lab_03_kubernetes_manifests.txt](project/results/labs/lab_03_kubernetes_manifests.txt) · manifests [project/k8s/](project/k8s/)

⚠️ NOT RUN on a cluster: the lab machine can't run nested containers (kind and k3s need them). The manifests were generated and checked offline. To try them, install [kind](https://kind.sigs.k8s.io/) or minikube on your Mac, `kind load docker-image foodrun-etl:1.0.0`, change the image name and `kubectl apply -f k8s/foodrun-etl.yaml`.

---

## 1. The mental model
- A **cluster** has a **control plane** (API server, scheduler, etcd, controllers) and **worker nodes** (VMs) that run pods.
- You don't start containers yourself. You **declare** the desired state as YAML objects (`kubectl apply -f`), and controllers keep making reality match it. That's the same declarative idea as Terraform (lesson 06).
- A **pod** is the smallest unit: one or more containers that share a network address and volumes. Pods are disposable; controllers create and replace them.

## 2. Objects you'll meet
| Object | What it is | Data example |
|---|---|---|
| **Deployment** | N identical long-running pods, rolling updates | Airflow API server, Kafka Connect workers, a metrics exporter |
| **StatefulSet** | Pods with stable names and their own disks | Kafka brokers, Cassandra, ZooKeeper (operators manage these for you) |
| **Job** | Pods that run to completion, with retries | A backfill, a one-off migration |
| **CronJob** | Creates Jobs on a schedule | Nightly FoodRun ETL (this lesson) |
| **Service** | Stable DNS name and load balancing for pods | `kafka-bootstrap:9092`, the Airflow UI |
| **ConfigMap / Secret** | Configuration and sensitive values, mounted as env vars or files | `FOODRUN_ENV`, the database DSN |
| **PersistentVolumeClaim** | A request for storage | Landing files, a broker's log directory |
| **ServiceAccount** | The pod's identity; bound to a cloud role (IRSA on EKS, Workload Identity on AKS/GKE) | Lets the ETL pod read S3/ADLS with no keys |
| **Namespace** | A folder for objects, with its own quotas and permissions | `foodrun-data` |

## 3. FoodRun's CronJob
From [k8s/foodrun-etl.yaml](project/k8s/foodrun-etl.yaml), the important parts:
```yaml
apiVersion: batch/v1
kind: CronJob
metadata: {name: foodrun-etl-nightly, namespace: foodrun-data}
spec:
  schedule: "30 2 * * *"
  timeZone: Asia/Kolkata
  concurrencyPolicy: Forbid          # never two runs at once
  startingDeadlineSeconds: 3600
  jobTemplate:
    spec:
      backoffLimit: 2                # retries
      activeDeadlineSeconds: 3600    # kill a hung run
      ttlSecondsAfterFinished: 86400 # clean up finished jobs
      template:
        spec:
          restartPolicy: Never
          serviceAccountName: foodrun-etl
          securityContext: {runAsNonRoot: true, runAsUser: 10001}
          containers:
            - name: etl
              image: registry.example.com/foodrun-etl:1.0.0     # pinned tag (or digest), never :latest
              args: ["--input", "/data/orders.csv"]
              envFrom:
                - configMapRef: {name: foodrun-etl-config}
                - secretRef: {name: foodrun-db}
              resources:
                requests: {cpu: 250m, memory: 256Mi}
                limits: {memory: 512Mi}
              securityContext:
                allowPrivilegeEscalation: false
                readOnlyRootFilesystem: true
                capabilities: {drop: ["ALL"]}
```
Why each setting matters for a data job:
- **`concurrencyPolicy: Forbid`**: if last night's run is still going, don't start a second one that writes the same partition.
- **`backoffLimit` + `activeDeadlineSeconds`**: bounded retries and a timeout, the same ideas as Airflow's `retries` and `execution_timeout` (Ch 16). A job that hangs forever is worse than one that fails.
- **Requests** decide where the pod is scheduled (the node must have that much free). **Limits** cap it: going over the memory limit gets the container **OOMKilled** (exit code 137), the Kubernetes version of "Spark executor lost". A CPU limit throttles; many teams set no CPU limit on purpose.
- **runAsNonRoot** only works if the image has a numeric non-root user, which is why lesson 01's Dockerfile uses uid 10001.
- **The Secret in the file is a placeholder.** Kubernetes Secrets are only base64-encoded, not encrypted, so they don't belong in git. In production, the External Secrets Operator or the Secrets Store CSI driver syncs them from AWS Secrets Manager or Azure Key Vault.

## 4. What the lab did without a cluster
1. **Generated YAML with kubectl** (`--dry-run=client -o yaml`). That's the quickest way to get a correct skeleton:
   ```bash
   kubectl create job foodrun-etl-manual --image=foodrun-etl:1.0.0 --dry-run=client -o yaml -- foodrun-etl --input /data/orders.csv
   ```
2. **Listed the objects** in the production manifest: Namespace, ConfigMap, Secret, CronJob. With a cluster you'd add `kubectl apply --dry-run=server`, which validates against the real API schema and admission policies without creating anything.
3. **Ran policy checks** with [k8s_policy.py](project/k8s_policy.py), the kind of rules Kyverno, OPA Gatekeeper or conftest enforce in CI and at admission:
   ```
   ok   k8s/foodrun-etl.yaml CronJob/foodrun-etl-nightly
   FAIL k8s/bad-job.yaml Job/quick-fix
        - container etl: image 'foodrun-etl:latest' is not pinned (use a version tag or digest)
        - container etl: no resource requests/limits
        - container etl: may run as root (set runAsNonRoot)
        - container etl: env FOODRUN_DSN has a literal secret (use secretKeyRef)
   ```
   Each of those four is a real incident pattern: `:latest` changes under you, no limits lets one job starve a node, root widens a breakout, and a literal password ends up in git and in `kubectl get -o yaml`.

## 5. kubectl you should be able to read
```bash
kubectl get pods -n foodrun-data                  # list (add -o wide for nodes, -w to watch)
kubectl describe pod <pod> -n foodrun-data        # events: scheduling failures, image pull errors, OOMKilled
kubectl logs <pod> -n foodrun-data [-f] [--previous]
kubectl get cronjob,job -n foodrun-data
kubectl create job --from=cronjob/foodrun-etl-nightly manual-rerun -n foodrun-data   # run a CronJob now
kubectl exec -it <pod> -- sh
kubectl apply -f k8s/ ; kubectl delete -f k8s/
```
Common pod states: `Pending` (no node has enough resources, or a PVC isn't bound), `ImagePullBackOff` (wrong image name or no registry credentials), `CrashLoopBackOff` (the container keeps exiting; read `logs --previous`), `OOMKilled` (raise the memory limit or fix the job).

## 6. Data tools on Kubernetes
- **Spark:** `spark-submit --master k8s://https://<api-server> --deploy-mode cluster` creates a driver pod, which creates executor pods. The Kubeflow Spark Operator adds a `SparkApplication` object. Dynamic allocation needs shuffle tracking (Ch 11).
- **Airflow:** the KubernetesExecutor runs each task in its own pod; `KubernetesPodOperator` runs any image as a task, which is how teams run the FoodRun image from a DAG. The official Helm chart deploys Airflow itself.
- **Kafka:** the Strimzi operator manages brokers, topics and users as Kubernetes objects.
- **Flink, Trino, Spark Connect, JupyterHub:** all have operators or Helm charts.
- **Managed clusters:** EKS (AWS), AKS (Azure), GKE (Google). On Databricks, Glue and EMR Serverless you don't see Kubernetes at all, which is often the better choice for a small team.

**Helm** packages a set of manifests as a versioned, parameterized chart (`helm install airflow apache-airflow/airflow -f values.yaml`). **Kustomize** (built into kubectl) patches a base set of manifests per environment, which is similar to Terraform modules and bundle targets.

## 7. Interview answer
> "Kubernetes runs containers declaratively: you describe Deployments for long-running services and Jobs or CronJobs for batch work, and controllers keep the cluster in that state. For a batch data job I'd use a CronJob with concurrencyPolicy Forbid, bounded retries and a deadline, a pinned image, memory requests and limits sized from real runs, a non-root security context, config from a ConfigMap, secrets synced from a secret manager, and a service account bound to a cloud role instead of keys. Policy-as-code in CI rejects manifests that break those rules. Spark and Airflow both have native Kubernetes modes, but for a small team a managed service is often simpler."

---

**Next:** [04: CI/CD with GitHub Actions and Azure DevOps](04-ci-cd-github-actions-azure-devops.md)
