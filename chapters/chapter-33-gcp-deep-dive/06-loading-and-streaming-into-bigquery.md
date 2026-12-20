# 06: Getting Data into BigQuery

> Batch loads are free, streaming costs a little, and querying files in place costs nothing to load but more to query. Pick by latency and how often the data is read.

**Real:** [gcp_real/bigquery.sql](project/gcp_real/bigquery.sql), [gcp_real/pubsub_to_bigquery.sh](project/gcp_real/pubsub_to_bigquery.sh)

---

## 1. The options
| Method | Latency | Cost | Use |
|---|---|---|---|
| **Load job** (`bq load`, `LOAD DATA`, client `load_table_from_uri`) | Minutes | Free (shared slot pool) | Files landing in GCS; daily or hourly batches |
| **Storage Write API** | Seconds | Per GiB ingested (first 2 TiB a month free) | Streaming from apps, Dataflow, Spark; exactly-once with committed streams |
| Legacy `insertAll` streaming | Seconds | Per 200 MiB | Old code; prefer the Write API |
| **Pub/Sub BigQuery subscription** | Seconds | Pub/Sub delivery cost | Messages straight into a table, no pipeline to run |
| **Dataflow** (Beam `WriteToBigQuery`) | Seconds to minutes | Dataflow workers | Streams that need parsing, joins, windows, dead letters |
| **External / BigLake tables** over GCS | none to load | Bytes read each query | Data read rarely, or shared with Spark |
| **BigQuery Data Transfer Service** | Scheduled | Mostly free for Google sources | Google Ads, YouTube, S3, Redshift, Teradata migrations, scheduled queries |
| **Datastream** | Seconds | Per GB processed | CDC from MySQL, Postgres, Oracle, SQL Server into BigQuery tables |

## 2. Load job details you get asked
- Formats: Avro and Parquet (schema inside, fastest), ORC, CSV, JSON lines. Prefer Avro or Parquet.
- `WRITE_APPEND`, `WRITE_TRUNCATE`, `WRITE_EMPTY`. To replace one day, load into the partition decorator `orders$20261201` with `WRITE_TRUNCATE`: an idempotent daily reload.
- Schema: autodetect for exploration; an explicit schema in production. `ALLOW_FIELD_ADDITION` lets new nullable columns in.
- Bad rows: `max_bad_records`, then inspect the job errors. Better: land raw strings and parse in SQL with `SAFE_CAST` and a quarantine table.
- A load job is atomic: all files in it commit or none do.

## 3. Streaming details
- The Storage Write API has a **default stream** (at-least-once, simplest) and **application-created committed streams** with offsets (exactly-once: a retried append with the same offset is ignored).
- **CDC**: write rows with `_CHANGE_TYPE` (`UPSERT` or `DELETE`) to a table with a primary key, and BigQuery applies them in the background. `max_staleness` trades freshness for cost.
- Streamed rows are queryable within seconds. DML on very recent streamed rows has some limits; check the current docs if you mix streaming with UPDATE.

## 4. Choosing, for FoodRun
| Data | Choice | Why |
|---|---|---|
| Orders from Postgres | Datastream → BigQuery | Managed CDC, no Kafka to run |
| App click events | Pub/Sub → BigQuery subscription (raw) → scheduled SQL | Cheapest path that's seconds fresh |
| Events needing sessionization or fraud rules in real time | Pub/Sub → Dataflow → BigQuery | Windows, state, dead letters |
| Partner CSVs once a day | GCS → load job into the day's partition | Free and idempotent |
| A 50 TB archive read twice a year | BigLake table over Parquet in GCS (Coldline) | Don't pay to store it twice |

The mini project builds the Pub/Sub → GCS → load → MERGE path on emulators.

## Check yourself
1. How do you make a daily reload of one day's data idempotent with a load job?
2. What makes the Storage Write API exactly-once, and when is the default stream enough?
3. Why might you query files in place instead of loading them?

---

**Next:** [07: Pub/Sub](07-pubsub.md)
