# 02: Loading Data: Stages, COPY INTO, Snowpipe, Streaming

> All batch loading goes through a stage and COPY INTO. Continuous loading is the same COPY run by Snowpipe when files land. Row-by-row streaming uses Snowpipe Streaming or a connector. Know which to use and what each costs.

**Code:** [project/labs/lab_02_loading.py](project/labs/lab_02_loading.py) · real SQL: [project/snowflake_sql/02_loading.sql](project/snowflake_sql/02_loading.sql)

---

## 1. The lab
```
-- files in the stage (PUT gzips them)
landing/customers.csv.gz      2234
landing/order_events.json.gz  43804

-- COPY INTO results (file, status, rows_parsed, rows_loaded)
   ('landing/order_events.json.gz', 'LOADED', 1488, 1488)
   ('landing/customers.csv.gz', 'LOADED', 300, 300)

-- the same COPY again: Copy executed with 0 files processed.
EVENT_ROWS 1488
```
COPY INTO keeps **load metadata for 64 days**: a file already loaded is skipped, so rerunning a load is safe. (`FORCE = TRUE` reloads everything. A file with the same name but changed content has a new checksum/ETag, so COPY loads it again: watch for duplicates when an upstream system rewrites files in place.)

## 2. Stages
| Stage | Where files live | Use |
|---|---|---|
| User `@~` / table `@%t` | Snowflake-managed | Quick tests |
| Named internal `@landing` | Snowflake-managed | Uploads with `PUT` / `snow stage copy` |
| Named external `@s3_landing` | Your S3/ADLS/GCS bucket via a **storage integration** | Production: files land from other systems |

## 3. COPY INTO options you'll be asked about
| Option | Meaning |
|---|---|
| `FILE_FORMAT` | CSV, JSON, PARQUET, AVRO, ORC, XML; named formats are reusable |
| `PATTERN` | Regex on file names |
| `ON_ERROR` | `ABORT_STATEMENT` (default for COPY), `CONTINUE`, `SKIP_FILE`, `SKIP_FILE_n%` |
| `VALIDATION_MODE` | Dry run: `RETURN_ERRORS` without loading |
| `MATCH_BY_COLUMN_NAME` | Load Parquet/CSV columns by name |
| Transform `SELECT $1, METADATA$FILENAME ...` | Add file name, load time; light reshaping |
| `PURGE` | Delete files after loading |
Check what happened with `COPY_HISTORY` / `LOAD_HISTORY`.

**File sizing:** aim for 100–250 MB compressed per file. One giant file loads on one thread; millions of tiny files waste per-file overhead.

## 4. Continuous and streaming options
| Option | Latency | How | Billing |
|---|---|---|---|
| Scheduled COPY (task/Airflow) | Minutes–hours | Run COPY on a schedule | Warehouse time |
| **Snowpipe** (`AUTO_INGEST`) | ~1 minute | Cloud event (SQS/Event Grid/Pub/Sub) triggers serverless COPY | Serverless, per file + compute |
| **Snowpipe Streaming** | Seconds | SDK or Kafka connector writes rows, no files | Serverless, cheaper than file-based for streams |
| Kafka connector | Seconds–minutes | Uses Snowpipe Streaming (or Snowpipe) | Same |
| **Openflow** | Varies | Managed connectors (databases via CDC, SaaS, files), based on Apache NiFi | Openflow runtime |
| External / Iceberg tables | Query in place | No load at all | Query compute |

## Check yourself
1. A COPY job retried after a timeout. Will it double-load? Why?
2. 2 million 10 KB files land every day. What's wrong and how do you fix it?
3. When would you pick Snowpipe Streaming over Snowpipe?

---

**Next:** [03: Semi-Structured Data: VARIANT and FLATTEN](03-semi-structured-data.md)
