# 01: Spark on Cloud Platforms: Databricks, EMR, Dataproc, Synapse, HDInsight, Fabric

> So far Spark ran on your laptop (`local[4]`). In a job it runs on a managed cluster. The Spark code is the same; what changes is **who manages the cluster, how you pay, where the data and permissions live, and how jobs are scheduled**. This lesson maps the options so you can talk about any of them and pick one in a design round.

## What you'll learn
- What each platform manages for you, and what you still own
- Cluster types: long-running, job (ephemeral), serverless
- How to choose, and what interviewers want to hear

No lab: this is the map for lessons 02–04.

---

## 1. What "running Spark on cloud" means
```
           your code (PySpark / SQL / notebooks / wheels)
                         │ spark-submit / Jobs API / notebook
              ┌──────────▼──────────┐
              │ cluster manager     │  YARN (EMR, Dataproc, HDInsight), Kubernetes (EMR on EKS, Spark on GKE/AKS),
              │                     │  Databricks' own, serverless (no cluster you see)
              └──────────┬──────────┘
         driver + executors on VMs (or containers)
                         │ reads/writes
              object storage: S3 / ADLS Gen2 / GCS   ← data lives here, NOT on the cluster
                         │ governed by
              catalog: Unity Catalog / Glue Data Catalog / Hive metastore / BigLake / Purview
```
The big shift from on-prem Hadoop: **storage and compute are separate**. Clusters are cattle: create one for a job, delete it after. Data stays in object storage, so many clusters (and engines) can share it.

## 2. The platforms
| Platform | Cloud | What it is | Typical in |
|---|---|---|---|
| **Databricks** | AWS, Azure, GCP | Managed Spark + Delta + Unity Catalog + notebooks + Workflows; Photon engine; serverless compute | Most Spark job descriptions, especially in India's product and consulting firms |
| **AWS EMR** | AWS | Managed Hadoop/Spark on EC2, on EKS (Kubernetes), or **EMR Serverless** | AWS-native shops, cost-sensitive large batch |
| **AWS Glue** | AWS | Serverless Spark ETL jobs + the Glue Data Catalog + crawlers; billed per DPU-hour | Simpler AWS ETL, catalog for Athena |
| **GCP Dataproc** | GCP | Managed Spark/Hadoop clusters that start in ~90 s; **Serverless for Apache Spark** for batches | GCP shops, often next to BigQuery |
| **Azure Synapse Spark pools** | Azure | Spark inside Synapse Analytics workspaces | Azure enterprises (being superseded by Fabric ⚠️ VERIFY Microsoft's current guidance) |
| **Azure HDInsight** | Azure | Older managed Hadoop/Spark clusters | Legacy; new work rarely starts here |
| **Microsoft Fabric** | Azure | SaaS analytics with Spark notebooks, lakehouse on OneLake (Delta) | Growing in Microsoft-heavy companies |

Interview-safe framing: "Spark is the same everywhere; the platforms differ in cluster management, pricing, governance and integrations. I've used Databricks most; the concepts map to EMR and Dataproc."

## 3. Cluster types (the cost question hides here)
| Type | What | Use for | Watch out |
|---|---|---|---|
| **All-purpose / interactive** | Long-running, shared, notebooks attach to it | Development, exploration | Expensive if left on: set auto-termination (e.g. 30 min) |
| **Job cluster (ephemeral)** | Created for one job run, deleted after | Scheduled production jobs | Start-up time (minutes) per run; pools/instance pools reduce it |
| **Serverless** | Platform runs the compute; you don't size VMs | Spiky or small jobs, SQL, quick starts | Less control over configs; per-unit price can be higher; check feature support |
| **Autoscaling** | Workers added/removed between min and max | Variable load | Scaling down loses cached data and shuffle files (needs shuffle tracking / decommissioning) |
| **Spot / preemptible workers** | Spare capacity, 60–90% cheaper | Batch workers that can retry | Can be taken away; keep the driver on-demand |

On Databricks a production job usually runs on a **job cluster** (or serverless jobs compute) defined in the job JSON (lesson 04), not on the all-purpose cluster a developer uses. Running production on all-purpose compute is a classic cost mistake (all-purpose DBUs cost more ⚠️ VERIFY current SKUs).

## 4. What each managed platform does and doesn't do for you
| You get | You still own |
|---|---|
| Provisioning VMs, installing Spark, patching runtimes | Choosing runtime versions and upgrading jobs to them |
| Autoscaling, auto-termination | Picking node types, min/max workers, spot policy |
| Spark UI, logs to cloud storage | Reading them, alerting on failures (Ch 20) |
| Integration with IAM / service principals | Least-privilege access to buckets and tables |
| A catalog (UC / Glue / Dataproc Metastore) | Table design, partitioning, file sizes (Ch 7, 11) |

## 5. How the same job looks on each
| | Databricks | EMR | Dataproc | Synapse |
|---|---|---|---|---|
| Submit | Jobs API / Workflows task / notebook | `aws emr add-steps` (spark-submit step), EMR Serverless `start-job-run` | `gcloud dataproc jobs submit pyspark` / `batches submit` | Spark job definition / notebook in a pipeline |
| Storage path | `s3://`, `abfss://`, `gs://`, UC Volumes `/Volumes/...` | `s3://` (EMRFS) | `gs://` | `abfss://` |
| Catalog | Unity Catalog | Glue Data Catalog | Dataproc Metastore / BigLake | Synapse/Lake database, Purview |
| Delta | Built in | Add delta-spark jars (or use Iceberg/Hudi, which EMR supports natively) | Add jars, or Iceberg via BigLake | Built in |

## 6. Choosing (design-round answer)
1. **What does the company already use?** Cloud and skills matter more than features.
2. **Workload shape:** steady big batch (EMR/Dataproc on spot can be cheapest), mixed notebooks + jobs + ML + governance (Databricks), simple ETL on AWS (Glue), Microsoft-centric BI (Fabric/Synapse).
3. **Governance:** one catalog across engines (Unity Catalog, Glue + Lake Formation).
4. **Cost model:** VM cost only (EMR/Dataproc) vs VM + platform fee (Databricks DBUs) vs serverless units. Compare cost **per successful run**, not per hour (lesson 02).
5. **Operations:** who patches, upgrades, and is on call.

## Try it
1. Write the four-row "same job on each platform" table from memory.
2. For FoodRun (AWS, 50 GB/day batch, analysts in notebooks, strict PII rules), pick a platform and give three reasons.
3. Look up today's Databricks and EMR runtime versions and which Spark version each ships ⚠️ these change every few months.

## Key takeaways
- Spark code is portable; clusters, pricing, catalog and orchestration are what differ.
- Storage and compute are separate: data in object storage, clusters are temporary.
- Production jobs belong on job/serverless compute with auto-termination, not on shared interactive clusters.
- Spot workers + on-demand driver is the default cost lever for batch.

Next: [02: Cluster sizing and cost](02-cluster-sizing-and-cost.md)
