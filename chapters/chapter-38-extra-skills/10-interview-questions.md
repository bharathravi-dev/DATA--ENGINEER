# 10: Interview Questions

> Extra-skills questions for data engineer and architect roles. 🟢 basic · 🟡 intermediate · 🔴 advanced. The lesson number is in brackets.

## A. Spark in Scala and Java (Q1–Q6)

**Q1 🟢 Is Scala Spark faster than PySpark?** *(01)*
For DataFrame and SQL code, no: all languages build the same logical plan and run the same JVM code. Differences appear with UDFs (Python UDFs move data between the JVM and Python) and typed Dataset lambdas.

**Q2 🟡 What is the difference between a DataFrame and a Dataset in Scala?** *(01)*
A DataFrame is `Dataset[Row]`: untyped, columns checked at run time. A `Dataset[T]` (e.g. `Dataset[Order]`) is typed: field names and types are checked at compile time. Typed lambdas on Datasets are opaque to the optimizer and need deserialisation, so use column expressions for performance.

**Q3 🟡 Why can `ds.filter(o => o.status == "x")` be slower than `ds.filter($"status" === "x")`?** *(01)*
Catalyst cannot see inside a lambda, so it cannot push the filter into the Parquet scan or prune row groups, and every row must be turned into an object first.

**Q4 🟢 What does `Option[Double]` mean on a case class field?** *(01)*
The column is nullable. Use `exists`, `map`, `getOrElse`; never `.get`, which throws on `None`.

**Q5 🟡 Why do you mark Spark as `provided` in sbt?** *(01)*
The cluster already has Spark. Bundling it makes a huge jar and risks version conflicts with the cluster's Spark.

**Q6 🔴 A Scala job fails on the cluster with `NoSuchMethodError` in a Scala collection class. What happened?** *(01)*
Binary incompatibility: the jar was built for a different Scala version (e.g. 2.12) than the cluster's Spark (Spark 4 is 2.13 only), or a dependency pulled in a conflicting library. Align Scala versions and shade or exclude conflicts.

## B. Single-node engines (Q7–Q13)

**Q7 🟢 What are Polars and DuckDB, in one line each?** *(02)*
Polars: a multi-threaded DataFrame library in Rust with a lazy optimizer. DuckDB: an in-process analytical SQL database that queries Parquet/CSV/JSON directly.

**Q8 🟡 Why are Polars and DuckDB so much faster than pandas?** *(02)*
Columnar memory (Arrow), vectorised execution, all cores, query optimisation (predicate and projection pushdown), and streaming instead of loading everything. In our benchmark at 20M rows: pandas 18 s and 6.4 GB; Polars and DuckDB about 1 s with 118–897 MB.

**Q9 🟡 What is the difference between `pl.read_parquet` and `pl.scan_parquet`?** *(02)*
`read` loads the whole file eagerly. `scan` builds a lazy plan; on `collect` Polars pushes filters and column selection into the reader, reading less data.

**Q10 🟡 What is Apache Arrow and why does it matter?** *(02)*
A standard columnar in-memory format. Tools that share it can pass data without copying or serialising: DuckDB can query a Polars frame in place, Arrow-backed pandas conversion took 1 ms instead of 143 ms, and Spark's `toPandas` and pandas UDFs use it.

**Q11 🔴 How do you benchmark engines fairly?** *(02)*
Same data and queries; check that answers match (checksums) before comparing times; separate first run (start-up) from warm runs; run each engine in its own process; measure peak memory correctly (Linux `VmHWM`, plus the JVM for Spark); repeat and report the median; say what hardware it ran on.

**Q12 🟡 What are DuckDB's limits as a shared warehouse?** *(02)*
It runs inside one process; one writer per database file; no built-in user management or concurrency for many BI users. Use a warehouse, a lakehouse SQL endpoint or MotherDuck for that.

**Q13 🟢 How does DuckDB handle data larger than memory?** *(02)*
It spills intermediate results to disk when it reaches `memory_limit`, and streams scans. Polars uses its streaming engine (`collect(engine="streaming")`).

## C. Choosing the engine (Q14–Q17)

**Q14 🟡 When would you not use Spark?** *(03)*
When the data a job reads fits on one machine (say under ~100 GB after pruning), when start-up and minimum billing cost more than the work, or when the data already lives in a warehouse and SQL can do the transform.

**Q15 🔴 A 3 TB table, but the daily job reads an 8 GB partition. What engine?** *(03)*
A single-node engine (Polars/DuckDB) reading only that partition, or the warehouse if it lives there. Size the data the job reads, not the table. Keep Spark for the occasional full backfill.

**Q16 🟡 Spark took 10 s on 1M rows; Polars took 0.2 s. Is Spark slow?** *(03)*
No. Most of the 10 s is JVM and session start-up and task scheduling. At terabytes on many machines, Spark scales out and single-node tools cannot. Choose by data size and needs.

**Q17 🔴 How would you convince a team that runs everything on Databricks to use DuckDB for a small job?** *(03)*
Benchmark on a real day of data with matching answers, show cost per run including start-up and minimum billing, and offer to run DuckDB inside the existing orchestration and catalog so operations do not get harder. If the team's operating cost of a second tool outweighs the savings, stay on Spark.

## D. Regulated domains (Q18–Q26)

**Q18 🟢 What data must never be stored under PCI DSS?** *(04)*
Sensitive authentication data after authorisation: CVV/CVC, full track data, PINs and PIN blocks. Not even encrypted.

**Q19 🟡 Tokenization vs encryption for card numbers?** *(04)*
Encryption is reversible by anyone with the key, so systems holding encrypted PAN and access to keys stay in scope. Tokens are random and only the vault can map them back, so systems holding tokens can be out of scope. Tokens can keep the last 4 digits and fail Luhn so they are never mistaken for cards.

**Q20 🟡 How do you find card numbers in free text?** *(04)*
A regex for 13–19 digits (allowing spaces or dashes) plus the Luhn checksum to drop false positives like order ids; mask first 6/last 4 at most; alert the owning team; run it at ingestion and as a scheduled scan.

**Q21 🟡 What is HIPAA Safe Harbor?** *(04)*
One of two de-identification methods: remove 18 kinds of identifiers (names, contact details, record numbers, full dates except year, ZIP beyond 3 digits, and so on; ages over 89 grouped; low-population ZIP3 become 000). The other method is Expert Determination.

**Q22 🔴 A table passes Safe Harbor. Can it still identify people?** *(04)*
Yes. Combinations of remaining attributes (age, ZIP3, year, rare diagnosis) can be unique. Measure k-anonymity; generalise or suppress small groups. In our lab a Safe Harbor table still had k=1; suppressing 60 of 400 rows gave k=5.

**Q23 🟡 Which SOX controls affect a data pipeline?** *(04)*
For pipelines that feed financial reporting: access management, change management with approvals, separation of duties (author ≠ approver ≠ deployer), and operations (monitoring, reconciliations). Evidence must be kept and be tamper-evident.

**Q24 🔴 How do you make an audit log tamper-evident?** *(04)*
Hash-chain entries (each stores the hash of the previous one), keep the latest hash somewhere separate, and store logs on WORM storage (S3 Object Lock, immutable blob policies) or a ledger table. Our lab detected both an edited entry and an edited-and-rehashed entry.

**Q25 🟡 What does RBI payment data localisation mean for a data platform?** *(04)*
Payment system data must be stored only in India: choose Indian regions for those datasets, backups and DR; check that replication, log exports and SaaS tools do not copy it abroad; processing abroad must delete the data there and bring it back within RBI's window.

**Q26 🔴 How do you handle a right-to-erasure request in a Delta/Iceberg lakehouse?** *(04)*
Find all data via a person-to-data map; `DELETE` by key; compact and `VACUUM`/expire snapshots within the deadline, since old files and time travel still hold the data; handle raw files (rewrite or crypto-shred per-person keys); refresh extracts; record that backups expire and re-apply erasures on restore; log proof.

## E. Orchestrators and transform tools (Q27–Q30)

**Q27 🟢 Task-based vs asset-based orchestration?** *(05)*
Task-based (classic Airflow): you schedule steps. Asset-based (Dagster, Airflow 3 assets): you declare the tables you want and the tool tracks their lineage, freshness and materialisations, which makes backfills and impact analysis easier.

**Q28 🟡 Compare Airflow, Dagster, Prefect and Kestra in one line each.** *(05)*
Airflow: the standard, biggest ecosystem and managed options. Dagster: assets, lineage and checks first. Prefect: plain Python with decorators, quickest start. Kestra: declarative YAML with event triggers and many plugins.

**Q29 🟡 What does SQLMesh do that dbt Core does not?** *(05)*
It parses SQL to detect breaking vs non-breaking changes, shows a plan before running, tracks incremental intervals automatically, and creates cheap virtual dev environments that reuse prod tables.

**Q30 🟡 What is dbt Fusion?** *(05)*
dbt Labs' new engine written in Rust: faster parsing and SQL understanding (errors before the warehouse runs anything), same project format. In public beta since May 2025 and moving to GA adapter by adapter; check current support before adopting.

## F. Enterprise ingestion (Q31–Q34)

**Q31 🟡 How do you load a human-formatted Excel report reliably?** *(06)*
Pick the sheet by name, find the header by its words, flatten merged headers, drop blank/subtotal/footnote rows with counts, use one date rule per partner, parse amounts as text-safe, and reconcile to the report's own total. Put partner-specific settings in config.

**Q32 🟡 What goes wrong with legacy CSV files?** *(06)*
Wrong encoding (cp1252 read as UTF-8 gives mojibake), `;` delimiters with decimal commas, quoted newlines, a BOM in the first header, and secrets in free text.

**Q33 🔴 Design a production SFTP intake.** *(06)*
Key auth with a pinned host key; a manifest of loaded files (name, size, hash, status); skip files whose size is still changing; download to a temporary name, verify the partner's checksum, rename atomically; never delete the partner's copy unless agreed; reconcile, then publish; alert the partner on failure. Or use a managed SFTP service landing in object storage with the same checks.

**Q34 🟡 How would you ingest from SAP and Salesforce?** *(06)*
SAP: through supported extraction (ODP/CDS views via a connector, or SAP Datasphere/Business Data Cloud sharing), not raw database tables; handle deltas and fiscal calendars. Salesforce: Bulk API 2.0 for large pulls, incremental by `SystemModstamp`, query deleted records separately, respect daily API limits; or zero-copy sharing / managed connectors.

## Rapid fire
| Question | Short answer |
|---|---|
| Scala version for Spark 4? | 2.13 only |
| `===` in Scala Spark? | Column equality |
| Polars default quantile interpolation? | `nearest` (use `linear` to match `quantile_cont`) |
| DuckDB on a Polars frame? | `con.register("t", df)` or a replacement scan |
| Peak memory on Linux? | `VmHWM` in `/proc/<pid>/status` |
| Store CVV after authorisation? | Never |
| Mask PAN for display? | At most first 6 and last 4 |
| Do tokens pass Luhn? | They should not |
| Safe Harbor dates? | Year only |
| Ages over 89? | "90+" |
| k-anonymity k=1 means? | Someone is unique on those attributes |
| SoD in one line? | Author, approver and deployer are different people |
| RBI payment data? | Stored only in India |
| DPDP Rules notified? | 14 November 2025, phased over 18 months |
| GDPR breach notice? | 72 hours to the supervisory authority |
| Fixed-width layout name on mainframes? | COBOL copybook |
| Money in fixed-width files? | Integers in smallest unit, implied decimal |
| Mainframe text encoding? | EBCDIC (e.g. cp037) |
| SFTP "accept any host key"? | Never; pin it |
| Salesforce bulk extracts? | Bulk API 2.0 |

---

**Next:** [11: Practice Plan and Checklist](11-practice-plan-and-checklist.md)
