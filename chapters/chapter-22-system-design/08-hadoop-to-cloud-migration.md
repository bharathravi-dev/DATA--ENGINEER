# 08: Design: Migrating from On-Prem Hadoop to the Cloud

> "We have a 2 PB Hadoop cluster with 3,000 Hive tables and 800 Oozie jobs. Plan the move to the cloud." Migration questions are about risk: inventory, phasing, moving data, translating jobs, running both in parallel, and proving the new numbers match before anyone switches.

**Lab:** [project/labs/lab_07_hadoop_migration.py](project/labs/lab_07_hadoop_migration.py) · output [results/labs/lab_07_hadoop_migration.txt](project/results/labs/lab_07_hadoop_migration.txt)

---

## 1. Clarify
- Why migrate? (hardware end of life, cost, elasticity, new capabilities). The reason sets priorities.
- Inventory: data volume and growth, hot vs cold data, table formats (ORC/Parquet/text), jobs (Hive SQL, Spark, MapReduce, Sqoop, Oozie), consumers (BI tools, extracts), security (Kerberos, Ranger).
- Constraints: deadline, downtime tolerance, compliance (data residency), budget, team skills.

## 2. Strategy
| Option | What | When |
|---|---|---|
| Lift and shift | Hadoop on cloud VMs / managed Hadoop (EMR, Dataproc, HDInsight) | fast exit from the data centre; keeps the old problems |
| **Re-platform** | object storage + Spark/Databricks + open table formats; Hive SQL mostly kept | the common middle path |
| Re-architect | lakehouse/warehouse redesign, streaming, dbt | most benefit, most effort and risk |
Most real programmes re-platform first, then modernise domain by domain.

## 3. Phases
```
0. assess: inventory tables/jobs/consumers (metastore + job logs), usage (what's actually read?), dependencies
1. foundation: landing zone, network (Direct Connect/ExpressRoute), IAM, catalog, CI/CD, monitoring
2. data: bulk copy cold data (DistCp / transfer appliances), then incremental sync of hot partitions
3. pipelines: translate jobs (Hive SQL -> Spark SQL, Oozie -> Airflow/Workflows), convert to Delta/Iceberg
4. parallel run: both systems produce outputs; reconcile daily (counts, sums, row hashes)
5. cutover per domain (strangler): move consumers one at a time; old system read-only as fallback
6. decommission: after a sign-off period; archive what must be kept
```
Use **waves**: a pilot domain with real users first, then the rest, ordered by value and risk. Delete what nobody uses (often 30–50% of tables ⚠️ an estimate, measure yours from access logs).

## 4. Deep dives
**Moving the data.** 2 PB over 10 Gbps at 70% ≈ 26 days of continuous copying (lesson 02). Options: offline appliances for the bulk, network for the delta; DistCp with checksums; copy hot partitions last and sync them until cutover.

**Translating semantics, not just syntax.** The lab's migration has three realistic bugs:
1. `''` meant null in Hive; copied as-is, so null counts differ (714 vs 0 in a partition).
2. Timestamps in IST converted with +5 hours instead of +5:30: every row changes, but counts and sums stay equal.
3. A failed copy task lost files for one partition (5,000 vs 4,500 rows).

**Reconcile at three levels** during the parallel run, daily:
| Level | Catches | Cost |
|---|---|---|
| Row counts per partition | lost/duplicated files | cheap |
| Column sums, null counts, min/max | type, null and filter bugs | cheap |
| Order-independent row hashes (`bit_xor(hash(...))` per partition) | value changes that keep counts and sums (the time-zone bug) | moderate |
The time-zone bug is invisible to the first two levels; only the hash finds it. After the fix, all 10 partitions match. Exercise 16 drills from a mismatched hash down to the exact rows.

**Job translation.** Hive SQL runs mostly unchanged on Spark SQL, but check: `INSERT OVERWRITE` semantics, UDFs (Java JARs), dynamic partitioning settings, case sensitivity, implicit casts, `ORDER BY` without `LIMIT`. Automated converters help (sqlglot for dialects, vendor migration tools ⚠️ VERIFY). Every translated job gets a test with known outputs.

**Security mapping.** Kerberos + Ranger policies → cloud IAM + Unity Catalog / Lake Formation grants. Inventory who has access to what; don't copy over-permissive grants by default.

## 5. Failure handling, cost, security, monitoring
- **Failures/rollback:** cutover per consumer with the old path still available; reconciliation must be green N days in a row before switching.
- **Cost:** double running costs during the parallel run: keep it short per wave; right-size the cloud from measured usage, not from the old cluster size.
- **Monitoring:** migration dashboard: tables copied, jobs translated, reconciliation status per table, consumers moved.

## 6. Follow-ups
- *"The business can't freeze changes for 6 months."* Waves + dual-write or sync until cutover; changes applied to both during parallel run.
- *"How do you know a table is unused?"* Metastore access logs, HDFS audit logs, query history over 90 days; announce, then archive.
- *"Iceberg or Delta?"* Ch 25: both open; pick by the target platform; avoid a third format.

## Check yourself
1. Name the three reconciliation levels and what each catches.
2. Why did the time-zone bug pass counts and sums?
3. How would you order migration waves?
4. Estimate copy time for 800 TB over 10 Gbps, and what you'd do instead.

---

**Next:** [09: Mini Project: Design FoodRun's Data Platform (a Full Mock Interview)](09-mini-project-foodrun-platform-design.md)
