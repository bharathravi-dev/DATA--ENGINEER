# 03: spark-submit and Its Parameters

> Notebooks are for exploring; production jobs are **applications** launched with `spark-submit` (directly, or by EMR steps, Dataproc jobs, Airflow operators and Databricks `spark_python_task`, which all build a spark-submit underneath). This lesson runs a real `spark-submit` and explains each flag.

## What you'll learn
- The anatomy of a spark-submit command: master, deploy mode, resources, confs, files, app args
- Client vs cluster deploy mode
- Why configs belong on the command line (or job definition), not hard-coded
- Exit codes: how schedulers know a job failed

**Lab:** [project/labs/lab_03_spark_submit.py](project/labs/lab_03_spark_submit.py) runs [submit_job.py](project/labs/submit_job.py) · output in [results/labs/lab_03_spark_submit.txt](project/results/labs/lab_03_spark_submit.txt)

---

## 1. A real run
```
.../spark-submit \
  --master local[2] \
  --name foodrun-daily-revenue \
  --driver-memory 1g \
  --conf spark.sql.shuffle.partitions=8 \
  --conf spark.sql.adaptive.enabled=true \
  --conf spark.executor.memory=2g \
  --py-files .../submit_helpers.py \
  .../submit_job.py \
  --run-date 2026-03-01 \
  --rows 200000
```
The job prints the configuration it received:
```
spark.app.name                   = foodrun-daily-revenue
spark.master                     = local[2]
spark.driver.memory              = 1g
spark.executor.memory            = 2g
spark.sql.shuffle.partitions     = 8
spark.sql.adaptive.enabled       = true
spark.submit.pyFiles             = submit_helpers.py
run_date=2026-03-01 rows=200000 cities=7 first={'city_id': 0, 'revenue': 17128342.0, 'revenue_gst': 17984759.1}
default parallelism=2
exit code 0 (schedulers like Airflow/Workflows decide success from this)
```
Everything **before** the script path is for Spark; everything **after** it goes to your program (`argparse`). The job builds its session with a bare `SparkSession.builder.getOrCreate()`, so the same code runs locally, on EMR or on Kubernetes with different flags.

## 2. The flags you'll use
| Flag | Meaning | Example |
|---|---|---|
| `--master` | Cluster manager | `yarn`, `k8s://https://host:443`, `spark://host:7077`, `local[4]` |
| `--deploy-mode` | Where the **driver** runs | `client` (on the machine you submit from), `cluster` (inside the cluster) |
| `--name` | App name in UI/history server | `foodrun-daily-revenue` |
| `--driver-memory`, `--driver-cores` | Driver resources | `4g` |
| `--executor-memory`, `--executor-cores` | Per-executor resources (lesson 02) | `19g`, `5` |
| `--num-executors` | Fixed executor count (YARN/K8s) | `30`; or dynamic allocation instead |
| `--conf k=v` | Any Spark setting | `spark.sql.shuffle.partitions=400`, `spark.dynamicAllocation.enabled=true` |
| `--py-files` | Extra `.py`/`.zip`/`.whl`-style deps shipped to executors | `deps.zip` |
| `--files` | Files copied to each executor's working dir | `config.yaml` |
| `--jars`, `--packages` | JVM jars (JDBC drivers, connectors), from a path or Maven coordinates | `--packages org.postgresql:postgresql:42.7.4` |
| `--properties-file` | A file of `k v` settings | `prod.conf` |

**Client vs cluster mode.** In client mode the driver runs where you typed the command (your laptop, an Airflow worker, an EMR primary node): good for interactive work, but if that machine dies the job dies, and the driver's network distance to executors matters. In cluster mode the driver runs on a cluster node: the norm for production on YARN/K8s. On Databricks you don't choose: the driver is a node of the job cluster.

**Settings precedence:** values set in code (`SparkSession.builder.config(...)`) > `--conf` flags > `spark-defaults.conf`. That's why hard-coding `spark.sql.shuffle.partitions` in code is a trap: ops can't tune it without a code change. Some settings (driver memory in client mode, `spark.jars.packages`) only work at launch because the JVM already exists by the time your code runs.

## 3. Exit codes are the contract with the scheduler
```
exit code 2; the job said: bad --run-date 'not-a-date'
```
Airflow, Databricks Workflows, Step Functions and EMR steps decide success from the driver's exit code. So:
- Validate arguments early and `sys.exit(non_zero)` with a clear message.
- Don't catch-and-print exceptions at the top level and then exit 0: the run shows green while data is missing.
- Data-quality failures should fail the job too (or be routed explicitly), Ch 20.

## 4. Packaging Python code for production
1. Put the pipeline in a package (`foodrun_pipelines/`) with tests (Ch 2 L16).
2. Build a wheel (`python -m build`) and ship it: `--py-files dist/foodrun_pipelines-1.2.0-py3-none-any.whl` on YARN, a `python_wheel_task` on Databricks, or a custom container image on Kubernetes/EMR on EKS.
3. Third-party Python deps: a packed venv/conda env (`--archives env.tar.gz#env` + `spark.pyspark.python=./env/bin/python`), cluster libraries, or a container image. ⚠️ VERIFY the recommended way on your platform; it differs.
4. Keep the entry point thin: parse args, build the session, call tested functions.

## 5. On each platform
```bash
# EMR (step = spark-submit run on the cluster)
aws emr add-steps --cluster-id j-XXXX --steps Type=Spark,Name=daily,ActionOnFailure=CONTINUE,\
Args=[--deploy-mode,cluster,s3://foodrun-code/submit_job.py,--run-date,2026-03-01]
# Dataproc
gcloud dataproc jobs submit pyspark gs://foodrun-code/submit_job.py --cluster=etl --region=asia-south1 -- --run-date 2026-03-01
# Kubernetes (Spark's native K8s scheduler)
spark-submit --master k8s://https://<api-server> --deploy-mode cluster \
  --conf spark.kubernetes.container.image=<registry>/foodrun-spark:1.2.0 local:///opt/app/submit_job.py --run-date 2026-03-01
```
⚠️ NOT RUN: these need cloud accounts. Note the `--` before app args in `gcloud`.

## Try it
1. Add `--conf spark.sql.shuffle.partitions=3` and also set it to 50 inside `submit_job.py` with `.config(...)`. Which wins?
2. Remove `--py-files`. What error do you get, and when (submit time or when the UDF runs)?
3. Make the job exit 1 when the result has fewer than 7 cities, and check the exit code in the lab.

## Key takeaways
- Spark flags before the script, app arguments after it.
- Production drivers usually run in cluster mode; configs come from the launcher, not code.
- The exit code is how schedulers know a run failed: never swallow errors.

Next: [04: Cloud orchestration](04-cloud-orchestration.md)
