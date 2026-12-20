# 09: The GCP Track: GCS, Dataproc, Composer, Cloud SQL, BigQuery, Pub/Sub, Dataflow, Vertex AI

> Even if you go deep on AWS or Azure, know GCP's data services well enough to map an architecture and explain the main differences, especially BigQuery and Dataflow, which have no exact equivalent elsewhere.

## What you'll learn
- The GCP data services and their AWS/Azure counterparts
- Projects, service accounts and IAM on GCP
- Pub/Sub + Dataflow (Apache Beam) for streaming
- A reference GCP platform for FoodRun

⚠️ NOT RUN: no GCP project in this setup. `gcloud`/`bq` commands follow Google's docs.

---

## 1. Resource model and IAM
- Organization > folders > **projects** (billing, quotas and IAM boundary) > resources.
- IAM: grant **roles** (basic, predefined like `roles/storage.objectViewer`, or custom) to **principals** (users, groups, **service accounts**) on a resource; policies inherit downward.
- Workloads run as service accounts. Avoid service account keys: use attached service accounts on VMs/Dataproc/Cloud Run, **Workload Identity** on GKE, **Workload Identity Federation** for GitHub Actions and other clouds.
- VPC Service Controls build a perimeter around BigQuery/GCS to stop data exfiltration.

## 2. Services
| Service | What | Notes |
|---|---|---|
| **GCS** | object storage | buckets, storage classes Standard/Nearline/Coldline/Archive, lifecycle rules, uniform bucket-level access; `gs://` paths |
| **Dataproc** | managed Spark/Hadoop | clusters start in ~90 s, preemptible/Spot secondary workers, **Dataproc Serverless** for Spark batches; GCS connector instead of HDFS |
| **Cloud Composer** | managed Airflow | Composer 2/3 on GKE; DAGs in a GCS bucket |
| **Cloud SQL** / AlloyDB | managed MySQL, PostgreSQL, SQL Server / high-performance PostgreSQL | private IP, Cloud SQL Auth Proxy, read replicas; Datastream for CDC into BigQuery |
| **BigQuery** | serverless warehouse | Chapter 17 lesson 02; BigLake tables over GCS (Iceberg), BigQuery ML |
| **Pub/Sub** | global messaging | topics/subscriptions (pull, push, BigQuery and GCS subscriptions), ordering keys, at-least-once (exactly-once delivery option for pull) |
| **Dataflow** | managed Apache Beam runner | unified batch + streaming, autoscaling, windowing and watermarks |
| **Dataplex / Data Catalog** | governance, catalog, data quality | |
| **Vertex AI** | ML platform + Gemini and partner models (incl. Claude) | pipelines, feature store, vector search |

## 3. Pub/Sub + Dataflow
Beam's model (the origin of the watermark/window ideas in Chapter 14): a **pipeline** of **PTransforms** over **PCollections**, with event-time **windows**, **watermarks** and **triggers**. The same code runs batch or streaming, locally (DirectRunner), on Dataflow, Flink or Spark runners.
```python
# ⚠️ NOT RUN: streaming city revenue per 1-minute window, Pub/Sub -> BigQuery
import json, apache_beam as beam
from apache_beam.options.pipeline_options import PipelineOptions
from apache_beam.transforms.window import FixedWindows

opts = PipelineOptions(streaming=True, project="foodrun-prod", region="asia-south1", runner="DataflowRunner")
with beam.Pipeline(options=opts) as p:
    (p | beam.io.ReadFromPubSub(subscription="projects/foodrun-prod/subscriptions/orders-dataflow")
       | beam.Map(json.loads)
       | beam.Filter(lambda o: o["status"] == "delivered")
       | beam.Map(lambda o: (o["city"], o["amount"]))
       | beam.WindowInto(FixedWindows(60))
       | beam.CombinePerKey(sum)
       | beam.Map(lambda kv: {"city": kv[0], "revenue": kv[1]})
       | beam.io.WriteToBigQuery("foodrun-prod:marts.city_revenue_1m", schema="city:STRING,revenue:FLOAT",
                                 write_disposition="WRITE_APPEND"))
```
Dataflow vs Spark Structured Streaming: Dataflow is serverless with autoscaling and Beam's richer triggers; Spark gives one engine for lakehouse batch and streaming (Databricks/Dataproc). Many GCP teams also skip the processing step: a Pub/Sub **BigQuery subscription** writes messages straight into a table.

## 4. FoodRun on GCP (reference)
```
Cloud SQL (orders DB) --Datastream CDC--> BigQuery raw   (or GCS + BigLake Iceberg)
mobile events --Pub/Sub--> Dataflow (sessionize, enrich) --> BigQuery
partner files --GCS--> Dataproc Serverless Spark --> GCS (Iceberg) / BigQuery
dbt (BigQuery adapter) staging -> marts;  Composer orchestrates;  Dataplex quality + catalog
Looker / Looker Studio on BigQuery;  Vertex AI for ML and LLM enrichment
```

## 5. Interview answer
> "On GCP the lake is GCS, Spark runs on Dataproc or Dataproc Serverless, Airflow on Composer, and BigQuery is the serverless warehouse. Streaming is Pub/Sub plus Dataflow, Google's Beam runner with event-time windows and watermarks, or a BigQuery subscription for simple loads. Workloads use service accounts with Workload Identity instead of keys, and VPC Service Controls protect against exfiltration."

---

**Next:** [10: Cloud Concepts Common to All: Networking, IAM, Least Privilege](10-networking-and-security-common.md)
