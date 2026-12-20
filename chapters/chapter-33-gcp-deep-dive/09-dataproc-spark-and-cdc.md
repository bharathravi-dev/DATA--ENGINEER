# 09: Dataproc, Serverless Spark, Datastream and Kafka

> Not everything on GCP is Beam or SQL. Spark runs on Dataproc (clusters) or Serverless for Apache Spark (batches with no cluster). Database changes arrive through Datastream. Kafka users get a managed Kafka service.

**Real:** [gcp_real/dataproc_serverless.sh](project/gcp_real/dataproc_serverless.sh). The Spark code itself is Ch 8–12; the CDC concepts are Ch 14 and the Ch 31 capstone.

---

## 1. Spark on Google Cloud
| Option | You manage | Billing | Use |
|---|---|---|---|
| **Dataproc on Compute Engine** | Cluster size, image version, autoscaling policy | VMs + a small Dataproc fee, per second | Long-running or tuned clusters, Hadoop tools, custom images |
| Ephemeral Dataproc clusters | Create per job, delete after (Workflow Templates, Composer operators) | Only while the job runs | Nightly batch with cluster-level settings |
| **Serverless for Apache Spark** (formerly Dataproc Serverless) | Nothing; submit a batch or use an interactive session | Per DCU-hour while running | Most new Spark batch work |
| Dataproc on GKE | Kubernetes | GKE nodes | Teams standardised on Kubernetes |
| Spark in BigQuery (stored procedures, notebooks) | Nothing | Through BigQuery | Spark next to BigQuery data |
Google also offers the **Lightning Engine** for faster Spark (vectorised execution) on the managed options; check what's enabled in your region.

Rules that carry over from AWS EMR or Databricks:
- Keep data in GCS, not HDFS on the cluster, so clusters stay disposable.
- Preemptible / Spot secondary workers for cost, never for the driver or shuffle-heavy primaries.
- Use the **Spark BigQuery connector** (direct write method) to read and write BigQuery tables.
- **Iceberg** with the BigLake metastore lets Spark and BigQuery share the same tables (Ch 25).

## 2. Datastream: CDC without Kafka
```
MySQL / Postgres / Oracle / SQL Server / AlloyDB
   └─ Datastream (reads binlog / WAL / LogMiner)
        ├─► BigQuery tables (managed upserts, max staleness setting)
        └─► Cloud Storage (Avro/JSON files) → Dataflow template → anywhere
```
| Topic | What to know |
|---|---|
| Backfill + CDC | Initial snapshot, then changes; per-table backfill can be rerun |
| Postgres | Needs logical replication, a publication and a replication slot (exactly like Debezium in Ch 31) |
| Into BigQuery | Tables keep the source primary key; Datastream applies upserts. `max_staleness` trades freshness for query cost |
| Schema changes | Added columns flow through; type changes need care |
| Private connectivity | Private Service Connect or VPC peering to reach databases without public IPs |
Same failure as the Ch 31 drill: if the stream stops, the source's replication slot holds WAL and the disk grows. Alert on stream status and slot lag.

## 3. Kafka on Google Cloud
- **Google Cloud Managed Service for Apache Kafka**: real Apache Kafka, you choose vCPUs and memory, Google runs brokers and upgrades. Managed Kafka Connect clusters for connectors.
- Confluent Cloud on GCP Marketplace if you want the Confluent ecosystem (Schema Registry, ksqlDB, Flink).
- Dataflow and Spark both read Kafka; BigQuery doesn't read Kafka directly (use a connector, Dataflow, or Pub/Sub).
- Pick Pub/Sub for new GCP-native event fan-out; Kafka when you already have Kafka apps or need Kafka Connect and Debezium (lesson 07).

## Check yourself
1. Why prefer an ephemeral cluster or a serverless batch over a long-running Dataproc cluster for a nightly job?
2. What does Datastream need on a Postgres source, and what happens to the source if the stream stops?
3. When would you choose Managed Kafka over Pub/Sub?

---

**Next:** [10: Orchestration and Transformations: Composer, Workflows, Dataform](10-orchestration-composer-workflows-dataform.md)
