# 04: AWS Processing: Glue, EMR, Athena, Redshift

> Four services process data on AWS. The Glue Data Catalog is the shared metastore that ties them together. Know when each one fits.

## What you'll learn
- Glue Data Catalog: databases, tables, partitions; crawlers vs explicit registration
- Glue jobs (serverless Spark) vs EMR (clusters, Serverless, on EKS)
- Athena: serverless SQL on S3, bytes-scanned pricing
- Redshift in an AWS lake (Spectrum, zero-ETL); Lake Formation

**Lab:** [project/labs/lab_04_glue_catalog_athena.py](project/labs/lab_04_glue_catalog_athena.py) · output [results/labs/lab_04_glue_catalog_athena.txt](project/results/labs/lab_04_glue_catalog_athena.txt)

---

## 1. Glue Data Catalog
A Hive-metastore-compatible catalog: **databases** contain **tables** with schema, format (SerDe), S3 location and **partition keys**; each partition has its own location. Athena, Glue jobs, EMR, Redshift Spectrum and Lake Formation all use it.

The trap the lab shows: files exist but the table has no partitions registered, so queries return **nothing**:
```
partitions registered so far: 0
-> a query now would find NO data: files exist, but the catalog doesn't know the partitions
registered 70 partitions, e.g. ['2026-03-01', 'Bengaluru'] -> s3://foodrun-lake-dev/curated/orders/order_date=2026-03-01/city=Bengaluru/
```
Ways to register partitions:
| Way | Notes |
|---|---|
| Glue **crawler** | scans S3, infers schema, adds partitions; convenient but can guess types wrong and costs DPU time; schedule it or trigger on events |
| `MSCK REPAIR TABLE` / `ALTER TABLE ADD PARTITION` | from Athena/Spark; MSCK is slow on many partitions |
| API `batch_create_partition` from the writer | precise, immediate (what the mini project's handler does) |
| **Partition projection** (Athena) | no catalog entries: partitions computed from a pattern in table properties; best for date-partitioned data with many partitions |
| **Iceberg / Delta tables** | the table format tracks files; no partition registration at all (Athena, Glue, EMR read Iceberg natively) |

## 2. Glue jobs vs EMR
| | Glue (ETL jobs) | EMR |
|---|---|---|
| What | serverless Spark (and Python shell, Ray) | managed Hadoop/Spark/Hive/Presto/Flink clusters |
| Sizing | DPUs (workers G.1X, G.2X ...), auto scaling | you choose instance types, counts, Spot; or **EMR Serverless** (no cluster), or **EMR on EKS** |
| Startup | seconds to a minute or two | cluster: minutes; Serverless: fast with pre-initialized capacity |
| Good for | scheduled ETL jobs, catalog-integrated, little ops | big or long-running workloads, custom libraries, cost control with Spot, interactive notebooks |
| Extras | job bookmarks (incremental), DynamicFrames, visual editor, Data Quality rules | full control of Spark config (Chapter 11), bootstrap actions |

A Glue job script (⚠️ NOT RUN):
```python
import sys
from awsglue.context import GlueContext
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext

args = getResolvedOptions(sys.argv, ["JOB_NAME", "run_date"])
glue = GlueContext(SparkContext.getOrCreate())
spark = glue.spark_session
df = spark.table("foodrun_curated.orders").where(f"order_date = '{args['run_date']}'")   # Glue catalog as metastore
(df.groupBy("city").sum("amount")
   .write.mode("overwrite").format("parquet")
   .save(f"s3://foodrun-lake-prod/gold/city_revenue/order_date={args['run_date']}/"))
```
On EMR the same Spark code runs with `spark-submit` (Chapter 12) and `--conf spark.hadoop.hive.metastore.client.factory.class=com.amazonaws.glue.catalog.metastore.AWSGlueDataCatalogHiveClientFactory` (or the EMR "use Glue as metastore" setting).

## 3. Athena
Serverless SQL (Trino/Presto engine) over S3 via the catalog. Pay per byte scanned (about USD 5/TB, 10 MB minimum per query ⚠️ VERIFY) or provisioned capacity. Lab, same data, three queries:
```
SELECT sum(amount) ... (no filter)                   partitions  70/70  scanned   0.72 MB
... WHERE order_date = '2026-03-10'                  partitions   5/70  scanned   0.05 MB
... WHERE order_date = '2026-03-10' AND city = 'Pune' partitions   1/70  scanned   0.01 MB
check vs Python on the source rows (2026-03-10, Pune): 275,995.03 -> match: True
```
Cost and speed levers: Parquet/ORC (columnar, compressed), partitions or projection, select only needed columns, compact small files, `CTAS` to write optimized copies, workgroups with per-query data limits.

## 4. Redshift in the lake
- Load with `COPY` from S3 (parallel, Parquet) or query in place with **Redshift Spectrum** (external schema on the Glue catalog).
- **Zero-ETL** integrations replicate Aurora/RDS/DynamoDB into Redshift continuously.
- Details of distribution and sort keys: Chapter 17 lesson 03.

## 5. Lake Formation
Fine-grained permissions on catalog tables (database/table/column/row/cell, tag-based access control) enforced for Athena, Glue, EMR and Redshift Spectrum, plus cross-account sharing. Instead of complex S3 bucket policies per team, register the lake location with Lake Formation and grant on tables. (On Databricks, Unity Catalog plays this role.)

## 6. Interview answer
> "The Glue Data Catalog is the metastore all AWS engines share; partitions must be registered (crawler, explicit API, MSCK) or computed with partition projection, unless you use Iceberg/Delta. For processing I use Glue jobs for scheduled serverless ETL, EMR (or EMR Serverless) when I need control, Spot pricing or long-running work, Athena for ad-hoc SQL on S3 billed by bytes scanned, and Redshift for high-concurrency BI. Lake Formation provides table- and column-level permissions on top of S3."

---

**Next:** [05: AWS Streaming and Serverless: Kinesis, MSK, Lambda, Bedrock](05-aws-kinesis-lambda-bedrock.md)
