# 03: Choosing the engine (and when not to use Spark)

> **Goal:** pick pandas, Polars, DuckDB, Spark or the warehouse for a workload, and defend the choice in one minute. Exercise 2 turns these rules into code.

## 1. Why this matters
"We use Spark for everything" costs money: clusters that start for 4 minutes to process 200 MB, and teams that debug JVM errors for jobs a laptop could run. "We never need Spark" fails the day a table reaches 5 TB. Architects are paid to choose with numbers.

## 2. Start with four questions
1. **How big is the data the job actually reads?** Not the table, the columns and partitions this job touches after pruning. A 2 TB table filtered to one day and 6 columns may be 3 GB.
2. **Where does the data live and where must the result go?** If it is already in Snowflake or BigQuery, the cheapest engine is usually the warehouse itself (ELT with SQL or dbt). Moving data out to process it is often the biggest cost.
3. **What does the job need besides compute?** Streaming with state, retries of failed tasks across machines, a shared catalog with access control, many concurrent users, ML on the same data.
4. **Who maintains it?** A team that knows Spark well will ship faster on Spark even when Polars would be faster on paper.

## 3. A decision table
| Situation | Choice | Why |
|---|---|---|
| Under ~1 GB, exploratory, notebooks, small team scripts | pandas or Polars | Simple; pandas has the biggest ecosystem |
| 1–100 GB on one machine, batch | **Polars or DuckDB** | 10–50× faster than pandas, no cluster to run, starts in milliseconds |
| Ad-hoc SQL on files in a lake, analyst-friendly | **DuckDB** | SQL on Parquet/Delta/Iceberg directly, runs in a laptop or a Lambda |
| Bigger than one machine, or many TB joins/sorts | **Spark** (Databricks, EMR, Dataproc, Fabric) | Distributed shuffle, task retry, scales out |
| Data already in the warehouse, SQL transforms | **Warehouse SQL / dbt** | No data movement; the warehouse scales; the team already knows SQL |
| Low-latency streaming with state | Flink or Spark Structured Streaming (Ch 14, 35) | Single-node engines are batch tools |
| Many concurrent BI users | The warehouse or a lakehouse SQL endpoint | DuckDB is in-process, one writer per file |

Exercise 2's rule of thumb: Spark if the job needs cluster features or the data is more than ~10× the machine's RAM; Spark also when the team is on Spark and the data is bigger than RAM; otherwise DuckDB for interactive SQL and Polars for pipelines. It is a starting point for a conversation, not a law.

## 4. The cost view (rough, December 2026 list prices, verify before quoting)
A daily job that reads 20 GB of Parquet and writes 1 GB:
- **Polars on a container** (e.g. 8 vCPU / 32 GB, ~10 minutes a day on a serverless container service): cents a day.
- **Spark cluster** with a 4–5 minute start-up and a minimum billing period: start-up alone can cost more than the work. Serverless Spark options cut start-up but add a per-unit premium.
- **Warehouse SQL** if the data already lives there: the scan is paid per byte (BigQuery) or per second of warehouse (Snowflake). Often the cheapest and simplest.

The point to make in an interview: for small and medium data, **start-up time and minimum billing units decide the cost, not processing speed** (see Chapter 37 lesson 07).

## 5. Patterns that mix engines
- **DuckDB inside a Spark-free orchestrator task:** an Airflow/Dagster task runs DuckDB over yesterday's partition and writes Parquet to S3. Common for "medium data".
- **Polars for preprocessing, warehouse for serving:** heavy cleanup of partner files on one machine, then `COPY INTO` the warehouse.
- **Spark for the big bronze → silver step, DuckDB/Polars for small gold marts and tests.**
- **DuckDB in CI** to test SQL models on sample data fast (Chapter 37's `check_sql.py` does this for five dialects).
- **Arrow as the hand-off** between all of them (lesson 02).

## 6. Signs you picked wrong
| Sign | Likely fix |
|---|---|
| Cluster start-up is longer than the job | Single-node engine or serverless |
| pandas job killed by out-of-memory | Polars lazy/streaming or DuckDB; read only needed columns |
| Single-node job is fast but fails nightly and nobody notices | Add orchestration, retries and alerts (lesson 05); the engine was fine |
| Spark job spends most time in one task | Skew (Ch 11), not "Spark is slow" |
| You export from the warehouse to process in Python and load back | Do it in warehouse SQL |

## 7. A one-minute answer to rehearse
"I size the data the job really reads after pruning. Under about 100 GB I prefer Polars or DuckDB on one machine: they're fast, cheap and simple to run. If the data is already in the warehouse I keep the transform there in SQL or dbt. I move to Spark when the data outgrows one machine, when I need distributed retries or streaming state, or when the platform and team are already on Spark. I'd prove the choice with a quick benchmark on a real day of data, checking that the answers match, not just the times."

## 8. Check yourself
- A 3 TB table, but the daily job reads one partition of 8 GB. Which engine and why?
- Your team runs everything on Databricks. A new 500 MB daily file arrives. Would you still use Spark? What would you say to the team?
- Why is "Spark took 10 seconds on 1 million rows" not a reason to drop Spark?

---

**Next:** [04: Regulated domains: payments, health, finance, banking and privacy law](04-regulated-domains-pci-hipaa-sox-banking.md)
