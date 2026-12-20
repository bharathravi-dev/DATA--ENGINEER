# 11: Practice Plan and Checklist

## 2-week plan (about 1.5 hours a day)
| Day | Do | Done when |
|---|---|---|
| 1 | `./run_local.sh`; lesson 02; read `results/bench.md` | You can explain why pandas used 6 GB at 20M rows |
| 2 | Lesson 02 again: rewrite Q1 and Q2 yourself in Polars and DuckDB; exercise 1 | Your answers match the benchmark's checksums |
| 3 | Lesson 01; install a JDK and coursier or scala-cli; run `scala/build.sh` | Scala and Java outputs are identical to PySpark |
| 4 | Lesson 01; exercise 7; change the Scala job to add top 3 riders | It compiles and the counts make sense |
| 5 | Lesson 03; exercise 2; rehearse the one-minute answer | You can defend an engine choice with numbers |
| 6 | Lesson 04 PCI part; `compliance/lab.py`; exercise 3 | You can explain why tokens fail Luhn |
| 7 | Lesson 04 HIPAA, SOX parts; exercise 4; exercise 8 | You can explain k=1 after Safe Harbor |
| 8 | Lesson 04 RBI, DPDP, GDPR; exercise 9 | You have an erasure runbook for a lakehouse |
| 9 | Lesson 05; run Dagster and Prefect files; try `dagster dev` on your laptop | You can show the asset graph and a retry |
| 10 | Lesson 05 SQLMesh; change a model, run the demo, read the plan; exercise 10 | You can explain breaking vs non-breaking |
| 11 | Lesson 06; `make_messy_files.py`; open the Excel and the `.dat` file in an editor; exercise 5 | You can list the 7 Excel steps from memory |
| 12 | Lesson 06 SFTP; exercise 6 | You can name 5 rules of a production SFTP pull |
| 13 | Mini project (lesson 07) including the four "break it" steps | You saw NOT PUBLISHED for each break |
| 14 | Interview questions 1–34 aloud | You can answer Q11, Q17, Q22, Q26 and Q33 in 2 minutes each |

## Roadmap checklist
- [ ] I can read a Scala or Java Spark job and explain each step
- [ ] I know why typed lambdas and UDFs are slower than column expressions
- [ ] I can build a Scala Spark job with sbt and know why Spark is `provided`
- [ ] I can write the same query in pandas, Polars and DuckDB and check the answers match
- [ ] I can benchmark engines fairly, including peak memory
- [ ] I can pass data between Polars, DuckDB and pandas through Arrow without CSV
- [ ] I can choose between a single-node engine, Spark and warehouse SQL, and defend it
- [ ] I know what PCI DSS v4.0.1 requires of stored card data, and how tokenization shrinks scope
- [ ] I can find and mask card numbers in free text with the Luhn check
- [ ] I can apply HIPAA Safe Harbor and measure k-anonymity
- [ ] I can name the SOX ITGCs and build a tamper-evident change log
- [ ] I know RBI payment data localisation and the main DPDP Act and GDPR duties
- [ ] I can design erasure for a Delta/Iceberg lakehouse
- [ ] I can explain Airflow vs Dagster vs Prefect vs Kestra, and dbt vs SQLMesh
- [ ] I can load messy Excel, legacy CSV and fixed-width files and reconcile them
- [ ] I can design a production SFTP intake
- [ ] I know the standard routes to extract from SAP and Salesforce

## You have finished the course
This is the last chapter. Go back to the [roadmap](../../DATA_ENGINEERING_ROADMAP.md) and tick off the phases, then use [Chapter 29: Interview Playbook](../chapter-29-interview-playbook/README.md) to plan your interview preparation, and [Chapter 31: End-to-End Capstone](../chapter-31-end-to-end-capstone/README.md) plus [Chapter 37: Real-Cloud Labs](../chapter-37-real-cloud-labs/README.md) as your portfolio.

---

**You've reached the end of all 38 chapters.** Back to the [main README](../../README.md).
