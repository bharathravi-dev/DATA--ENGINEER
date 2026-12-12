# 20: 3-Week Practice Plan & Completion Checklist

## Daily routine (about 1–1.5 hours alongside the course)
| Time | Activity |
|---|---|
| 40 min | One topic file: read the "why", run every SQL block, then change it (add a column, break the grain, see what happens) |
| 20 min | Its "Try it yourself" questions, **on paper first** for design questions |
| 15 min | Exercises from [17-exercises.md](17-exercises.md), or 3 interview questions from [19](19-interview-questions.md) answered out loud |
| Always | When you query any table at work or in the course, ask: **what is the grain, what are the keys, how is history kept?** |

## 3-week plan
| Week | Files | Practice | Milestone |
|---|---|---|---|
| 1 | 01 Why, 02 ER & normalization, 03 Warehouse/lake/lakehouse, **04 Dimensional basics**, 05 Facts | Exercises A1–A8; normalise one real form you use (an invoice, a college timetable) to 3NF; draw a bus matrix for a business you know | You can declare the grain of any fact table and explain star vs snowflake, Kimball vs Inmon |
| 2 | 06 Dimensions, **07 SCD**, 08 Advanced patterns, 09 Data Vault, 10 OBT & modern | Exercises B1–B10; write the SCD2 load from memory twice (UPDATE+INSERT, then one MERGE); rebuild SCD2 from a change log | SCD2 load + point-in-time fact join written without notes; B exercises pass against the setup block |
| 3 | **11 Lakehouse**, 12 NoSQL, 13 Performance, 14 Naming/contracts, **15 Project**, 16 Case studies, 19 Interview Q | Run the [project](project/); add 2 extensions from file 15, section 7; C1–C6 and D1–D6 on paper; 2 timed mock designs (30 min each) | Project + tests in your GitHub repo with a README diagram; you can whiteboard any case from file 16 |

### How the course phases connect
| Course phase | Use this chapter for |
|---|---|
| Phase 1: Databricks, Hive | Medallion layers (03, 11); Hive/Delta tables as dimensions and facts; partitioning vs clustering (13) |
| Phase 2: PySpark | Write the SCD2 MERGE and fact loads in PySpark/Delta (07, 11); hash keys with `xxhash64` |
| Phase 3: Kafka, Cassandra, Airflow | Query-first Cassandra tables (12); CDC into SCD2 (07, Q49); orchestrating the project with Airflow (15, section 7) |

## Practice resources
| Resource | Good for |
|---|---|
| *The Data Warehouse Toolkit* (Kimball & Ross, 3rd ed.) | Chapters 1–3 (retail, inventory), 5 (SCDs) and the case-study chapters for practice designs |
| Kimball Group "Dimensional Modeling Techniques" pages (kimballgroup.com) | A free one-page summary of every pattern in files 04–08 |
| **dbt Learn** (free courses at learn.getdbt.com) | Staging → marts, snapshots (SCD2), tests: the modern version of file 10 |
| **Databricks Academy** (free self-paced courses) | Lakehouse modeling, Delta MERGE, DLT/Lakeflow `AUTO CDC` |
| dbdiagram.io or draw.io | Drawing ER diagrams and star schemas for your portfolio |
| DataLemur / StrataScratch (SQL sections) | SQL practice on fact/dimension-style data |
| Public datasets (NYC taxi trips, TPC-H / TPC-DS) | Practice designing stars from real, large data; TPC-DS is a ready-made retail star |

### Design challenges (try them with no hints, 20 minutes each)
1. A gym chain: memberships, check-ins, personal-training sessions. Which fact types?
2. A cricket analytics app: one row per ball? per over? per match? Defend the grain.
3. A payroll system where employees change department mid-month: model salary cost by department.
4. A marketplace (sellers and buyers are both "users"): role-playing or two dimensions?
5. Turn TPC-H (normalised) into a star schema; compare query counts and joins.

## Chapter 4 completion checklist

### Foundations
- [ ] I can explain conceptual vs logical vs physical models, and OLTP vs OLAP modeling
- [ ] I can normalise a table to 3NF and name the anomaly each step removes
- [ ] I can draw an ER diagram with correct cardinality, and resolve many-to-many with an associative table
- [ ] I can compare warehouse / lake / lakehouse, ETL / ELT, Inmon / Kimball, and explain the medallion layers

### Dimensional modeling
- [ ] I apply Kimball's 4 steps and **declare the grain first**, every time
- [ ] I can choose between star and snowflake, and build a bus matrix with conformed dimensions
- [ ] I know the four fact types and when each applies
- [ ] I classify measures as additive / semi-additive / non-additive, and store ratios as their parts
- [ ] I use surrogate keys (sequence or hash), an unknown member `-1`, and a date dimension with a fiscal calendar
- [ ] I recognise role-playing, junk, degenerate, outrigger and mini-dimensions

### History (SCD)
- [ ] I can explain SCD Types 0, 1, 2, 3, 4, 6 and 7, and choose a type per attribute
- [ ] I can write an SCD2 load (expire + insert) that is transactional and idempotent
- [ ] I can write the single-MERGE SCD2 (the UNION trick) on Delta, and I know `APPLY CHANGES`/`AUTO CDC` and dbt snapshots
- [ ] I use half-open `[valid_from, valid_to)` periods and point-in-time fact lookups
- [ ] I can rebuild SCD2 from a change log with `LAG`/`LEAD`, and handle late-arriving changes

### Advanced & modern
- [ ] Bridge tables with weights; closure tables for hierarchies; inferred members; allocations that reconcile
- [ ] Data Vault hubs, links and satellites, and when Data Vault is worth it
- [ ] OBT pros and cons; dbt layering; the semantic layer
- [ ] Lakehouse specifics: informational PKs, identity vs hash keys, MERGE / REPLACE WHERE, CDF, liquid clustering
- [ ] Query-first NoSQL modeling (partition and clustering keys; embed vs reference)
- [ ] Performance: partitioning/clustering choices, distribution keys, aggregates and materialized views

### Quality & delivery
- [ ] I name tables and columns consistently and document the grain in table comments
- [ ] I test grain uniqueness, referential integrity, SCD2 integrity, accepted values, reconciliation and freshness
- [ ] I can explain data contracts and lineage
- [ ] I ran the [project](project/) end to end, and broke it on purpose to see the tests fail

### Interview readiness
- [ ] I can answer the 60 questions in [file 19](19-interview-questions.md) out loud, each in under a minute
- [ ] I can whiteboard a warehouse design (clarify → processes → grain → dimensions → facts → patterns → physical → sample query) in 30 minutes
- [ ] I can tell the project story (file 15, section 8) and answer its follow-up questions
- [ ] I've done at least 3 of the case studies in [file 16](16-design-case-studies.md) on paper before reading the answers

## Portfolio checklist
- [ ] GitHub repo with the star-schema project, a README with the schema diagram, and the test output
- [ ] At least one extension: dbt version, Databricks/Delta port, or Airflow orchestration
- [ ] A short write-up (a blog post or the README) explaining your grain and SCD choices

---

**Previous chapter:** [Chapter 3: Linux & Shell Scripting](../chapter-03-linux-shell/README.md)
**Next chapter:** [Chapter 5: File Formats & Open Table Formats](../../ADDITIONAL_SYLLABUS.md#chapter-5-file-formats--open-table-formats)
