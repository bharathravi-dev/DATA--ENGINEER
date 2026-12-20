# 07: Deployment Modes and spark-submit

> A notebook is one way to run Spark. In production, Spark applications are usually launched with **`spark-submit`** (directly, or by Airflow, EMR steps, Dataproc jobs or Databricks "Spark submit" tasks). This lesson covers where the driver runs (**client vs cluster mode**), the cluster managers, and the flags you'll see in every job definition.

## What you'll learn
- Client mode vs cluster mode, and when to use each
- Cluster managers: local, Standalone, YARN, Kubernetes (and Databricks)
- The `spark-submit` flags that matter, and Python packaging (`--py-files`, archives)
- Dynamic allocation
- The order configs are applied in

**Hands-on:** the mini project ([12](12-mini-project-foodrun-spark-submit.md)) launches a real app with `spark-submit`.

---

## 1. Client vs cluster mode

```
CLIENT MODE                                         CLUSTER MODE
┌─────────────────┐                                 ┌─────────────────┐
│ your laptop /   │  spark-submit                   │ your laptop /   │  spark-submit  (then can disconnect)
│ edge node       │                                 │ edge node       │─────────┐
│  ┌───────────┐  │                                 └─────────────────┘         │
│  │  DRIVER   │──┼──► executors in the cluster      ┌──────────── cluster ──────▼──────────┐
│  └───────────┘  │                                  │  ┌───────────┐                       │
└─────────────────┘                                  │  │  DRIVER   │──► executors          │
 driver lives where you typed the command            │  └───────────┘  (driver in a container│
                                                     │                  on a worker node)    │
                                                     └───────────────────────────────────────┘
```

| | Client mode | Cluster mode |
|---|---|---|
| Driver runs | On the machine that ran `spark-submit` | Inside the cluster (a YARN container / K8s pod) |
| Output of `print` / `show()` | In your terminal | In the driver's log in the cluster |
| If you close the laptop | Application dies | Keeps running |
| Network | Driver ↔ executors over the client's network (slow if far away) | Driver next to executors |
| Use for | Interactive work, notebooks, `pyspark` shell, debugging | **Production** scheduled jobs |

Default is client. Set with `--deploy-mode cluster`. The mini project printed `deployMode=client` because local mode has no cluster.

---

## 2. Cluster managers

| `--master` | Manager | Where you meet it |
|---|---|---|
| `local`, `local[4]`, `local[*]` | None: one JVM, N threads | Laptop, unit tests |
| `spark://host:7077` | Spark **Standalone** | Small self-managed clusters |
| `yarn` | Hadoop **YARN** (Ch 5 lesson 07) | EMR, Dataproc, on-prem Hadoop |
| `k8s://https://host:443` | **Kubernetes** | Spark on EKS/AKS/GKE, the Spark operator |
| (none: managed) | **Databricks** | Its own cluster manager; you choose compute, not `--master` (Ch 6) |

Mesos support was removed in Spark 4.

---

## 3. spark-submit, flag by flag

```bash
spark-submit \
  --master yarn \
  --deploy-mode cluster \
  --name foodrun_daily_report \
  --driver-memory 4g \
  --executor-memory 8g \
  --executor-cores 4 \
  --num-executors 10 \
  --conf spark.sql.shuffle.partitions=400 \
  --conf spark.sql.adaptive.enabled=true \
  --py-files deps.zip \
  --files config/prod.yaml \
  pipeline/foodrun_daily_report.py --input s3://foodrun/orders/2026-03-01/ --api df
```

| Flag | Meaning |
|---|---|
| `--master`, `--deploy-mode` | Where and how (sections 1–2) |
| `--name` | Shown in the UI and logs |
| `--driver-memory`, `--driver-cores` | Driver resources |
| `--executor-memory`, `--executor-cores`, `--num-executors` | Executor resources (lesson 02 slot maths) |
| `--conf key=value` | Any Spark setting |
| `--py-files a.zip,b.py` | Extra Python modules shipped to executors |
| `--archives env.tar.gz#env` | A packed virtualenv/conda env (with `spark.pyspark.python=./env/bin/python`) |
| `--packages group:artifact:version` | JVM libraries from Maven, e.g. `io.delta:delta-spark_2.13:4.0.0` |
| `--jars` | Local JVM jars |
| `--files` | Plain files copied to each executor's working directory |
| after the script | Your program's own arguments (`argparse`) |

**Don't hard-code `.master()` in production code.** The mini project's script builds `SparkSession.builder.appName(...).getOrCreate()` with no master, so the same file runs locally, on YARN or on Kubernetes depending only on `spark-submit` flags.

---

## 4. Where config values come from (lowest to highest priority)

1. `spark-defaults.conf` on the cluster
2. `spark-submit --conf` / flags
3. `SparkSession.builder.config(...)` in code
4. `spark.conf.set(...)` at runtime (only for settings that can change at runtime, mostly `spark.sql.*`)

Resource settings like executor memory must be known **before** executors start, so set them at submit time, not with `spark.conf.set`.

---

## 5. Dynamic allocation

Instead of a fixed `--num-executors`, Spark can add executors when tasks are waiting and release idle ones:

```
--conf spark.dynamicAllocation.enabled=true
--conf spark.dynamicAllocation.minExecutors=2
--conf spark.dynamicAllocation.maxExecutors=50
--conf spark.dynamicAllocation.shuffleTracking.enabled=true   # needed without an external shuffle service (e.g. on K8s)
```

It's the open-source version of Databricks autoscaling. Good for jobs with uneven stages; set `maxExecutors` so one job can't take the whole cluster.

---

## Try it
1. Run `./run_local.sh` in the project. Change `--master local[4]` to `local[2]` for run 1. What happens to the time?
2. You submit in client mode from your laptop over VPN to a cluster in another region, and the job is slow before any task runs. Why might cluster mode help?
3. Write a `spark-submit` for Kubernetes running the mini project with 5 executors of 2 cores and 4 GB, using an image `foodrun/spark:4.0`. *(Look up `spark.kubernetes.container.image`.)*
4. Your job needs `requests` and your own `foodrun_utils` package on the executors. Give two ways to ship them.

Solutions: [14-solutions.md](14-solutions.md#07-deployment-modes-and-spark-submit).

---

**Next:** [08: RDDs, Partitions and Lineage](08-rdds-and-partitions.md)
