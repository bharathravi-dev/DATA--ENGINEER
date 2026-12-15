# 17: Interview Questions: Big Data, Hadoop & Hive

> **50 questions** on Hadoop and Hive that come up in data engineering interviews. Hadoop itself is rarely used for new projects, but interviewers still ask about it, because HDFS, MapReduce, YARN and the Hive Metastore explain how Spark, Databricks and lakehouses work. Each question has the answer an interviewer wants to hear, kept short enough to say out loud.
> Difficulty: 🟢 basic · 🟡 intermediate · 🔴 senior. The number in brackets is the lesson with the full explanation.
> **How to practise:** cover the answer, say yours out loud in under a minute, then compare. For 🔴 questions, also give one trade-off and one example from the [mini project](14-mini-project-foodrun-orders.md).

**Contents:** [Big data & distributed systems](#a-big-data--distributed-systems-q1q10) · [HDFS](#b-hdfs-q11q20) · [MapReduce, YARN & Spark](#c-mapreduce-yarn--spark-q21q30) · [Hive](#d-hive-q31q40) · [Partitioning, formats & scenarios](#e-partitioning-formats--scenarios-q41q50) · [Rapid-fire](#rapid-fire-round-answer-in-one-line)

---

## A. Big data & distributed systems (Q1–Q10)

**Q1 🟢 What is "big data"?** *(01)*
Data that one machine with ordinary tools can't store or process in a reasonable time, because of how much there is, how fast it arrives or how varied it is. There's no fixed size limit. The real test is "do I need many machines working together?" For example, a FoodRun spreadsheet of 10,000 orders isn't big data, but years of app click events are.

**Q2 🟢 Explain the 5 Vs.** *(01)*
**Volume:** how much data. **Velocity:** how fast it arrives (batch vs streaming). **Variety:** how many kinds (tables, JSON, logs, images). **Veracity:** how trustworthy it is (duplicates, missing values, bad timestamps). **Value:** whether it's worth anything to the business. The first three come from Doug Laney's 2001 note. Veracity and Value were added later, which is why you also see "3 Vs" or "7 Vs".

**Q3 🟢 Scale up vs scale out?** *(02)*
Scale up (vertical): buy a bigger machine with more CPU, RAM and disk. It's simple and needs no code changes, but it has a ceiling, gets expensive fast and leaves one machine that can fail. Scale out (horizontal): add more ordinary machines. It grows almost without limit on cheap hardware, but your software has to deal with the network, coordination and machines failing. Hadoop, Spark and Kafka all scale out.

**Q4 🟡 Why did Google build on commodity hardware, and what did that force on the software?** *(02, 04)*
Thousands of cheap machines cost far less than a few very large ones, and they kept growing with the web. But with thousands of machines, something breaks every day. So the software had to treat failure as normal: keep copies of the data, retry tasks automatically, and never depend on any single worker. The GFS paper (2003) and MapReduce paper (2004) describe this, and HDFS and Hadoop MapReduce were built from them.

**Q5 🟢 What is data locality, and why does it matter?** *(03)*
Moving computation to the machine that already holds the data, instead of copying the data across the network to the computation. A task's code is a few KB, but its data block is 128 MB, and network bandwidth is usually the bottleneck in a cluster. YARN tries to run each map task on a node (or at least a rack) that holds a copy of its block.

**Q6 🟢 How do distributed systems survive machine failures?** *(03)*
By replicating data (HDFS keeps 3 copies of every block on different machines and racks) and by making work restartable (a failed task simply runs again somewhere else, because tasks have no side effects). Masters watch workers through heartbeats, and the masters themselves are made highly available with standby nodes.

**Q7 🟡 State the CAP theorem. What does it really force you to choose?** *(03)*
A distributed data store can't be fully **C**onsistent (every read sees the latest write), fully **A**vailable (every request gets an answer) and **P**artition-tolerant (keeps working when the network splits) all at once. Network splits do happen, so P isn't optional. The real choice is what to give up *during a split*: refuse requests to stay correct (CP), or answer with possibly stale data (AP).

**Q8 🟡 Give a CP and an AP example from one product.** *(03)*
In FoodRun, the wallet balance must be CP: during a split it's better to refuse a payment than to let the same ₹500 be spent twice. Restaurant ratings or a "recently viewed" list can be AP: showing a slightly old value is fine, and the copies catch up after the split. Different parts of one product make different choices.

**Q9 🟡 Walk through the history from RDBMS to lakehouse in one minute.** *(04)*
Relational databases and warehouses (structured data, one big machine) → Google's GFS and MapReduce papers (2003–04) → Hadoop (2006): HDFS + MapReduce on commodity machines → Hive (around 2008): SQL on Hadoop with a Metastore → Spark: in-memory DAGs, much faster than MapReduce → cloud warehouses and data lakes on object storage (S3, ADLS, GCS) → lakehouse: open table formats (Delta, Iceberg) add ACID transactions to the lake. Each step kept something from the one before. (Dates after 2006 are approximate; see lesson 04's ⚠️ VERIFY note.)

**Q10 🔴 Hadoop is "legacy". Why should a data engineer still learn it?** *(04, 08, 09)*
Because modern tools are built on its ideas. Spark uses the same split → map → shuffle → reduce model, and runs on YARN in many companies. Cloud object storage replaced HDFS, but the block, replica and locality trade-offs are still how you reason about performance. The Hive Metastore lives on in Glue, Unity Catalog and Iceberg catalogs. Partitioning, columnar formats and the small-files problem are lakehouse problems too. Many companies also still run Hadoop clusters, or are migrating off them, and migration jobs need people who understand both sides.

---

## B. HDFS (Q11–Q20)

**Q11 🟢 What is HDFS, and what is it good and bad at?** *(05)*
A distributed file system that makes many machines' disks look like one big disk. It's good at storing very large files written once and read many times, with high throughput. It's bad at low-latency random reads, updating files in place (files are append-only), and millions of small files.

**Q12 🟢 What is a block? Default size, and why so large?** *(05)*
HDFS cuts each file into blocks, **128 MB** by default (64 MB in Hadoop 1). The blocks are spread over many machines. They are large for two reasons: fewer blocks mean less metadata for the NameNode to keep in memory, and the disk's seek time becomes a tiny part of each read. The last block only holds what's left over, so a 1 MB file uses 1 MB of disk, not 128 MB.

**Q13 🟢 NameNode vs DataNode?** *(05)*
The **NameNode** is the master. It keeps all metadata in memory: the folder tree, file → block list, and block → DataNode locations. It never stores file contents. **DataNodes** are the workers. They store the actual blocks on their local disks, send a heartbeat every 3 seconds, and send regular block reports. Clients get block locations from the NameNode, then read and write data directly with DataNodes.

**Q14 🟡 How does HDFS place the 3 replicas?** *(05)*
Rack awareness: the 1st copy goes on the writer's machine (or a random one), the 2nd on a machine on a **different rack**, and the 3rd on a **different machine on the same rack as the 2nd**. This survives losing a whole rack, while the data crosses between racks only once.

**Q15 🟡 Walk through an HDFS write.** *(05)*
The client asks the NameNode to create the file. For each block, the NameNode picks 3 DataNodes using the rack rules. The client streams the block to the first DataNode, which forwards it to the second, which forwards it to the third (a **pipeline**). Acknowledgements flow back along the pipeline. When all blocks are written, the client closes the file and the NameNode records it.

**Q16 🟡 Walk through an HDFS read.** *(05)*
The client asks the NameNode for the file's blocks. For each block, the NameNode returns the DataNodes holding it, closest first. The client reads each block directly from the nearest DataNode. If that DataNode fails or a checksum doesn't match, the client reads from the next copy. The NameNode is never in the data path.

**Q17 🟢 What happens when a DataNode dies?** *(05)*
Its heartbeats stop. After about 10 minutes 30 seconds (the default), the NameNode marks it dead and tells the surviving DataNodes to copy each block it held to other machines, until every block has 3 copies again. Reads keep working the whole time from the other copies.

**Q18 🟡 Is the Secondary NameNode a backup? How is NameNode high availability done?** *(05)*
No. The Secondary NameNode only does checkpoints: it merges the edit log into a new fsimage so that the NameNode restarts faster. It can't take over. Real HA uses an **active** and a **standby** NameNode. The active one writes every change to a group of **JournalNodes** (the Quorum Journal Manager). The standby replays those changes so it stays up to date. Both receive block reports, and ZooKeeper decides which one is active and triggers failover.

**Q19 🔴 What is the small-files problem, and how do you fix it?** *(05, 12)*
Every file, folder and block is an object in the NameNode's memory (a common estimate is about 150 bytes each ⚠️ VERIFY). Millions of tiny files fill the NameNode's RAM long before the disks fill. They also slow jobs down, because each file gets its own task, and the task spends more time starting up than reading. Fixes: compact files into bigger ones (to around the block size), stop over-partitioning, write fewer and larger output files, and use container formats like ORC, Parquet or SequenceFiles. The same problem exists on S3 and in Delta tables, where the usual fix is compaction (`OPTIMIZE` in Delta).

**Q20 🔴 Replication vs erasure coding?** *(05)*
3× replication costs 200% extra disk, but reads are fast and simple, and repairing a lost copy is cheap. Erasure coding (Hadoop 3), for example RS-6-3, stores 6 data pieces plus 3 parity pieces. It can lose any 3 pieces and still rebuild, and it costs only 50% extra. The price is more CPU, and reads that need several machines. Use replication for hot data and erasure coding for cold archives.

---

## C. MapReduce, YARN & Spark (Q21–Q30)

**Q21 🟢 Explain MapReduce with an example.** *(06)*
A two-step model for processing data in parallel. **Map:** each task reads one split of the input and emits (key, value) pairs, for example `(city, amount)` for each delivered FoodRun order. **Shuffle and sort:** the framework groups all the values for each key and sends each key to one reducer. **Reduce:** each reducer combines the values for its keys, for example summing them to get revenue per city. You write only map and reduce. The framework handles splitting, scheduling, retries and the shuffle.

**Q22 🟡 List all the phases of a MapReduce job.** *(06)*
Input split → record reader → **map** → (optional) **combiner** → **partition** (which reducer each key goes to) → sort and spill to local disk → **shuffle** (reducers fetch their partitions over the network) → merge-sort → **reduce** → output written to HDFS (with replication).

**Q23 🟡 What is a combiner, and when is it safe to use?** *(06)*
A "mini reducer" that runs on each mapper's output before the shuffle, so less data crosses the network. In the 100k-order FoodRun job, it cut the shuffle from 92,986 pairs to 28 and gave the same totals. Hadoop may run it zero, one or many times, so the operation must be **associative and commutative**: sum, count, max and min are fine. A plain average is not. Emit `(sum, count)` pairs instead, and divide only in the final reducer.

**Q24 🟡 What does the partitioner do, and what is data skew?** *(06)*
The partitioner decides which reducer gets each key. The default is `hash(key) mod number_of_reducers`, so all the values for one key meet in one place. **Skew** is when one key holds far more data than the others (Bangalore had 40,013 of the 100,000 orders, or think of a NULL key or a giant restaurant chain). One reducer then works for an hour while the rest sit idle. Fixes: a combiner, **salting** the hot key (`Bangalore_1`, `Bangalore_2`, … and then a second aggregation), a custom partitioner, and filtering junk keys early.

**Q25 🟡 How does MapReduce handle failed and slow tasks?** *(06)*
A failed task is retried on another machine, up to 4 attempts by default, and after that the job fails. If a machine dies, its tasks are rerun, even finished map tasks, because their output was on that machine's local disk. Slow "stragglers" get a second copy through **speculative execution**, and whichever copy finishes first wins. This only works because tasks have no side effects. A mapper that writes to a database or sends emails would do it twice.

**Q26 🟢 What problem did YARN solve?** *(07)*
In Hadoop 1, one JobTracker did two jobs: managing the cluster's resources and tracking every task of every job. It became a bottleneck (the commonly quoted limit is about 4,000 nodes ⚠️ VERIFY), and the cluster could only run MapReduce. YARN (Hadoop 2) split those jobs apart. A cluster-wide ResourceManager handles resources, and a per-job ApplicationMaster tracks tasks. Spark, Tez and other engines can share the same cluster.

**Q27 🟡 Name YARN's parts and walk through a job submission.** *(07)*
**ResourceManager** (one per cluster, with a scheduler), **NodeManager** (one per worker machine), **ApplicationMaster** (one per application) and **containers** (bundles of memory and vcores). Submission: the client submits the app to the RM → the RM starts the app's AM in a container → the AM asks the RM for containers, preferring nodes that hold its data → NodeManagers start the tasks in those containers → the AM tracks progress and retries failures → when the job finishes, the AM tells the RM, and the containers are released.

**Q28 🟡 FIFO vs Capacity vs Fair scheduler?** *(07)*
**FIFO:** jobs run in arrival order, so one big job blocks everyone. It's only fine for a single user. **Capacity:** the cluster is split into queues with guaranteed shares (for example 60% ETL, 30% analytics, 10% ad hoc). A queue can borrow idle capacity, and limits can be set on that borrowing. **Fair:** running jobs get an equal share on average over time, so small jobs finish quickly even while big ones run. Queues with weights are also supported. Pick Capacity for strict guarantees between teams, and Fair for many mixed interactive users.

**Q29 🟡 Why did Spark replace MapReduce?** *(08)*
MapReduce writes to disk between every step and between chained jobs, has only one map and one reduce per job, and its Java API is verbose. Spark: (1) keeps intermediate data in memory where it can, and can cache datasets that are reused; (2) builds a **DAG** of the whole pipeline and only splits it into stages at shuffles; (3) uses **lazy evaluation**, so it can optimize the whole plan before running it; (4) offers one engine for batch, SQL, ML and streaming, in Python, Scala, Java, SQL and R. It's especially faster for iterative jobs (ML) and multi-step pipelines.

**Q30 🔴 "Spark is 100× faster than MapReduce." Do you agree?** *(08)*
Only for some workloads. That figure comes from early Spark benchmarks ⚠️ VERIFY, mostly on iterative jobs where caching avoids rereading data. For a single-pass job that is mostly disk and network, the gain is much smaller: Spark still spills to disk and writes shuffle files. A better answer: "It depends. The biggest gains come from fewer disk round-trips across many steps and from caching. Measure your own job." Then mention the 2014 GraySort result as an example (lesson 08, ⚠️ VERIFY).

---

## D. Hive (Q31–Q40)

**Q31 🟢 What is Hive?** *(09)*
A data warehouse layer on Hadoop that lets you query files in HDFS (or S3) with a SQL dialect, HiveQL. Hive turns each query into distributed jobs: MapReduce at first, then Tez, or Spark. It isn't a database. It doesn't store data in its own format or handle small, fast transactions. It's for batch analytics on large files.

**Q32 🟢 Schema-on-read vs schema-on-write?** *(09)*
**Schema-on-write** (an RDBMS): the data is checked against the table's schema when you load it, and bad rows are rejected. **Schema-on-read** (Hive): the files are stored as they are, and the schema is applied when you query. A value that doesn't fit the column's type usually comes back as NULL instead of failing. Loading is fast and flexible, but bad data stays hidden until someone queries it, so you need data-quality checks.

**Q33 🟡 Name Hive's main parts.** *(09)*
Clients (Beeline, JDBC/ODBC) → **HiveServer2** (accepts connections and sessions) → **Driver** → **Compiler** (parses the query and plans it, using metadata from the Metastore) → **Optimizer** → **Execution engine** (Tez, MR or Spark on YARN) → data in HDFS or S3. The **Metastore** stores all the table definitions, partitions and file locations in a relational database.

**Q34 🟡 What is the Hive Metastore, and why does it outlive Hive?** *(09)*
A catalog that keeps table names, columns, types, file formats, locations and the partition list in an RDBMS (MySQL or PostgreSQL in production). It's what turns a folder of files into "a table". Many other engines (Spark, Presto/Trino, Impala) read the same Metastore, so they all see the same tables. Its ideas carry on in the AWS Glue Data Catalog (which speaks the Hive Metastore API, ⚠️ VERIFY wording), Databricks Unity Catalog and Iceberg catalogs.

**Q35 🟡 What are the three Metastore deployment modes?** *(09)*
**Embedded:** an in-process Derby database, one user at a time, only for testing. **Local:** the Metastore code runs inside HiveServer2 and connects to an external MySQL or PostgreSQL. **Remote:** a separate Metastore service (default port 9083 ⚠️ VERIFY) in front of the RDBMS. HiveServer2, Spark and Trino all connect to it. Remote is the production setup.

**Q36 🟢 Managed vs external tables?** *(11)*
**Managed:** Hive owns both the metadata and the files, in its warehouse folder. `DROP TABLE` deletes the files too. **External:** you own the files at a `LOCATION`, and Hive only borrows them. `DROP TABLE` removes only the metadata. Use external tables for raw data that lands from outside or is shared with other tools. Use managed tables for tables Hive builds itself, and for ACID tables, which must be managed.

**Q37 🔴 A teammate dropped a table and the data is gone. How do you prevent this happening again?** *(11)*
It was probably a managed table, or an external table with `external.table.purge=TRUE`. Watch out in Hive 4: a plain `CREATE TABLE` (non-ACID) is quietly turned into an external table **with** `external.table.purge=TRUE`, so DROP still deletes its files (seen on apache/hive:4.0.0, 2026-12-13; lesson 11). Prevention: make raw and shared data **external**, run `DESCRIBE FORMATTED` before any DROP and check `Table Type` and `Location`, restrict DROP permissions in production, turn on HDFS trash or object-store versioning so files can be recovered, and keep the raw landing zone separate and read-only. In a lakehouse, Delta or Iceberg time travel adds another way to recover.

**Q38 🟡 ORDER BY vs SORT BY vs DISTRIBUTE BY vs CLUSTER BY?** *(10)*
**ORDER BY:** a total order over all the output, which runs through **one reducer** (slow on big data, so use it with LIMIT). **SORT BY:** sorts within each reducer only, so you get several sorted pieces. **DISTRIBUTE BY:** decides which reducer each row goes to (rows with the same key go to the same reducer), with no sorting. **CLUSTER BY x:** a shortcut for `DISTRIBUTE BY x SORT BY x`.

**Q39 🟡 How does Hive do joins efficiently?** *(10, 12)*
**Common (shuffle) join:** both tables are shuffled by the join key, and the join happens in the reducers. This works for any size, but it's the most expensive. **Map join (broadcast):** a small table (like `restaurants`) is copied to every mapper, so there's no shuffle. Hive picks it automatically below a size limit (`hive.auto.convert.join=true`; in the apache/hive:4.0.0 image `hive.auto.convert.join.noconditionaltask.size` is 10,000,000 bytes, about 10 MB, checked 2026-12-13). **Bucket map join and sort-merge-bucket (SMB) join:** if both tables are bucketed on the join key (and sorted, for SMB), matching buckets are joined directly. Also: put the big table last in older Hive, filter early, and watch for skewed keys.

**Q40 🔴 Can Hive do UPDATE and DELETE? What's the catch?** *(10, 11)*
Yes, on ACID (transactional) tables, from Hive 0.14 onwards and more fully in Hive 3+. The catches: the table must be **managed** and stored as **ORC**, and the transaction manager has to be on (`hive.support.concurrency=true`, `DbTxnManager`). In the apache/hive:4.0.0 image both are **off** by default (`concurrency=false`, `DummyTxnManager`); setting those two in the session was enough to run UPDATE, DELETE and MERGE (checked 2026-12-13, lesson 10). Each change writes delta files that **compaction** later merges. Other engines can't safely write these tables directly. That's why lakehouse formats (Delta, Iceberg, Hudi) became the usual way to get ACID on a lake: they work across engines.

---

## E. Partitioning, formats & scenarios (Q41–Q50)

**Q41 🟢 What is a partition in Hive, and what is partition pruning?** *(12)*
A partition is a **folder** for each value of the partition column, for example `orders/order_date=2026-03-03/`. The partition column isn't stored inside the files. Hive reads it from the folder name. **Pruning:** when a query filters on the partition column (`WHERE order_date = '2026-03-03'`), Hive reads only the matching folders. In the mini project, that's 1 of the 7 days. You can check with `EXPLAIN DEPENDENCY`.

**Q42 🟡 Static vs dynamic partitioning?** *(12)*
**Static:** you name the partition in the statement: `INSERT … PARTITION (order_date='2026-03-03')`. **Dynamic:** Hive takes the value from each row and creates the folders itself. This needs `hive.exec.dynamic.partition=true` and usually `mode=nonstrict`. The partition column must be the **last column of the SELECT**, because Hive matches it by position. Limits stop runaway jobs: 1,000 partitions in total and 100 per node by default.

**Q43 🟡 How do you choose a partition column? What is over-partitioning?** *(12)*
Choose the column people filter on most that has a modest number of values. A date is the classic choice. Over-partitioning means using a high-cardinality column like `customer_id` (about 20,000 folders of about 5 rows each in the mini project). That brings back the small-files problem: queries get slower, and the NameNode fills up. Aim for partitions of a reasonable size (a common rule of thumb is at least hundreds of MB ⚠️ VERIFY).

**Q44 🟡 Partitioning vs bucketing?** *(12)*
A partition is a **folder per value**. It suits low-cardinality filter columns, and it speeds up `WHERE` by skipping folders. A bucket is a **file per hash slot**: `hash(col) mod n`, with a fixed n. It suits high-cardinality join columns like `customer_id`. All rows for one key land in the same file, and the file count stays fixed. Buckets speed up joins (bucket map join, SMB join) and sampling. You can combine them: each partition folder holds n bucket files.

**Q45 🟡 Files were copied straight into a partition folder, but the queries don't see them. Why?** *(12)*
The Metastore doesn't know the new partition exists. Hive only reads the partitions listed in the Metastore. Fix it with `MSCK REPAIR TABLE orders;` (scans the table folder and adds the missing partitions) or `ALTER TABLE orders ADD PARTITION (order_date='…');` (adds one partition, which is cheaper on large tables).

**Q46 🟢 Row storage vs column storage?** *(13)*
Row storage (CSV, an OLTP database) keeps each row's values together, which is good for reading or writing whole records. Column storage (ORC, Parquet) keeps each column's values together, which is good for analytics: a query that uses 3 of 20 columns reads only those 3. Similar values sit next to each other, so they compress well, and min/max statistics let readers skip whole chunks.

**Q47 🟡 ORC vs Parquet: when do you use each?** *(13)*
Both are columnar, compressed and splittable, with statistics for skipping data. **ORC** came from the Hive project. It's the best fit inside Hive, and Hive ACID tables need it. **Parquet** (from Twitter and Cloudera) is supported almost everywhere: Spark, Delta Lake, Iceberg, DuckDB, pandas and cloud warehouses. Default to Parquet for anything shared or heading towards a lakehouse. Use ORC when you stay in Hive and need ACID. Benchmarks go both ways, so measure on your own data.

**Q48 🟡 What does "splittable" mean, and why does gzip matter?** *(13)*
A splittable file can be read from the middle, so many tasks can process one file in parallel. A plain `.csv.gz` isn't splittable, so a 1 GB gzip file becomes **one** task while the other cores sit idle. bzip2 is splittable but slow. ORC and Parquet compress each chunk separately, so they stay splittable whatever codec you use (Snappy, ZLIB, ZSTD). Rule: land raw text uncompressed or as bzip2, then convert it to ORC or Parquet for querying.

**Q49 🔴 Design the FoodRun orders pipeline on Hadoop, end to end.** *(14)*
Raw CSV files land daily in an **external** table partitioned by `order_date` (raw data is never deleted by a DROP). A daily job does `INSERT OVERWRITE … PARTITION` into a **managed ORC** (or Parquet) table, casting types and filtering bad rows. Re-running a day replaces that day, so the job is safe to rerun. Bucket by `customer_id` if joins on customers are common. Queries filter on `order_date` for pruning. Business tables (revenue by city, top restaurants) are built from the clean table. Add data-quality checks such as row counts, NULL checks and status values, and compare totals with the source (for example, 92,986 delivered orders and ₹59,326,450 of delivered revenue in the 100k test data). Then say what you'd change on a modern stack: object storage, Spark and Delta or Iceberg.

**Q50 🔴 How would you migrate a Hive-on-HDFS warehouse to a lakehouse?** *(04, 09, 13)*
Inventory the tables, jobs, owners and usage, and start with the most valuable tables. Copy the data to object storage (DistCp, or managed tools) and convert it to Delta or Iceberg. Parquet tables can often be converted in place, but ORC usually needs a rewrite. Move the catalog (Hive Metastore → Unity Catalog, Glue or an Iceberg catalog). Rewrite HiveQL jobs in Spark SQL or dbt, and watch for dialect differences. Run the old and new pipelines in parallel and reconcile row counts and totals. Then switch consumers over and retire the old tables. Fix old problems on the way, such as small files, over-partitioning and missing tests, and don't rely on Hive ACID tables being readable by other engines.

---

## Rapid-fire round (answer in one line)

| Question | Answer |
|---|---|
| HDFS default block size? | 128 MB (64 MB in Hadoop 1) |
| HDFS default replication? | 3 |
| Who stores the metadata in HDFS? | The NameNode (in memory) |
| Is the Secondary NameNode a hot standby? | No: it only does checkpoints |
| DataNode heartbeat interval? | Every 3 seconds |
| Default partitioner? | HashPartitioner: `hash(key) mod reducers` |
| Can a combiner compute an average directly? | No: emit (sum, count), divide in the reducer |
| Default task retry attempts? | 4 |
| YARN's per-job process? | The ApplicationMaster |
| Which Hive sort keyword uses one reducer? | ORDER BY |
| `DROP TABLE` on an external table deletes the files? | No, unless `external.table.purge=TRUE` (Hive 4 sets it on tables it translates from plain `CREATE TABLE`) |
| Where does a partition value live? | In the folder name, not in the file |
| Command to find new partition folders? | `MSCK REPAIR TABLE t` |
| Bucket formula? | `hash(col) mod n_buckets` |
| File format required for Hive ACID? | ORC |
| Is `.csv.gz` splittable? | No |
| Default format for Delta Lake data files? | Parquet |

**Next:** [18-practice-plan-and-checklist.md](18-practice-plan-and-checklist.md)
