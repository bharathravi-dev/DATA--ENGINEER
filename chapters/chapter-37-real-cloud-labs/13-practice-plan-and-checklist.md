# 13: Practice Plan and Checklist

## 2-week plan (about 1.5 hours a day, plus cloud sessions)
| Day | Do | Done when |
|---|---|---|
| 1 | Lesson 01; `./run_local.sh`; MFA and budgets on any account you already have | You can say when each free offer ends and which budget can stop compute |
| 2 | Lesson 07; exercises 3, 5 | You can explain why the lab costs cents and forgetting costs hundreds |
| 3 | Lesson 05; sign up for Databricks Free Edition; exercise 9 | The bundle deploys, runs, and gold matches the reference |
| 4 | Lesson 04; GCP project with budget; exercise 6 | BigQuery gold matches; dry-run bytes recorded |
| 5 | Lesson 02 locally; exercises 2, 4 | You can draw the Step Functions graph and explain every guard rail |
| 6–7 | Lesson 02 on AWS; exercises 7, 8 | Evidence captured, teardown audit shows 0 |
| 8 | Lesson 06 (sign up for the Snowflake trial today); exercise 5 again with real refresh history | Gold matches; you know your credits used |
| 9–10 | Lesson 03 (start the Fabric trial and Azure account today) | ADF run succeeded; Fabric gold matches |
| 11 | Lesson 08; portfolio README with measured numbers | README has a table of runs, costs and one "what broke" |
| 12 | Mini project (lesson 09); exercise 1 | Readiness report READY; two real runs documented |
| 13 | Exercise 10: read every bill | Estimate vs actual table |
| 14 | Interview questions 1–32 aloud | You can answer Q6, Q25, Q30 and Q31 in 2 minutes each |

## Roadmap checklist
- [ ] I can set up a cloud account safely: MFA, no root keys, SSO, budgets, tags
- [ ] I know which budgets only alert and which can stop compute
- [ ] I can build and run an S3 + Glue + Athena + Step Functions pipeline with least-privilege IAM
- [ ] I can make Athena gold tables re-runnable with Iceberg
- [ ] I can move data with ADF using a managed identity and load a Fabric Warehouse
- [ ] I can port SQL between Trino, BigQuery, T-SQL, Databricks and Snowflake and name the traps
- [ ] I can control BigQuery cost with partitioning, clustering, byte caps and dry runs
- [ ] I can deploy a Lakeflow pipeline with a bundle on Databricks Free Edition
- [ ] I can run Snowflake safely: resource monitor, XS warehouse, dynamic tables with a sensible lag
- [ ] I can estimate a pipeline's cost from unit prices and minimums, and read a bill to the line item
- [ ] I tear down after every session and can prove it with an audit
- [ ] I have a portfolio README with real evidence and a STAR story

---

**Next chapter:** [Chapter 38: Extra Skills](../chapter-38-extra-skills/README.md)
