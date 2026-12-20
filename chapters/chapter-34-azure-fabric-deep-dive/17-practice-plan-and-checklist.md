# 17: Practice Plan and Checklist

## 2-week plan
| Days | Do | Done when |
|---|---|---|
| 1 | Lesson 01; `cd project && infra/up.sh`; `python common.py` | You can draw tenant → capacity → workspace → items → OneLake |
| 2 | Lesson 02; lab 02 | You can explain why reruns don't duplicate and why SAS writes got 403 |
| 3 | Lesson 03; lab 03 | You can explain partition keys, consumer groups and checkpoints with lab output |
| 4–5 | Lesson 04; lab 04; exercise 5 | You can write a rerun-safe MERGE and explain OPTIMIZE, V-Order, VACUUM |
| 6 | Lesson 05; lab 05; exercise 7 | You can explain why the watermark target had 320 rows and the CT target 318 |
| 7 | Lesson 06; lab 06; exercises 1, 2, 6 | You can write RLS, masking and MERGE in T-SQL from memory |
| 8 | Lesson 07; lab 07; exercises 3, 4 | You can write `summarize`, `bin`, `arg_max`, `make-series` without notes |
| 9 | Lessons 08–09; exercise 8 | You can choose the right security control for five requirements |
| 10 | Lessons 10–11; exercise 9 | You can diagnose a throttled capacity and argue Fabric vs Databricks |
| 11 | Mini project (lesson 13) | `all checks pass: True` and you can tell the interview story |
| 12 | Exercises 10–11 written answers | Your migration plan has a reconciliation step |
| 13 | Lesson 12; DP-700 practice assessment on Microsoft Learn; optional exercise 12 on a trial | You know your weakest domain |
| 14 | Interview questions 1–35 aloud | You can answer Q12, Q23, Q33 and Q35 in 2 minutes each |

## Roadmap checklist
- [ ] I can explain Entra ID, subscriptions, resource groups, RBAC and managed identities
- [ ] I can explain Fabric capacities, CUs, smoothing, throttling and workspaces
- [ ] I can design an ADLS/OneLake layout with safe reruns, shortcuts and lifecycle rules
- [ ] I can produce and consume Event Hubs with partition keys, consumer groups and checkpoints
- [ ] I can build bronze/silver/gold Delta tables with a rerun-safe MERGE and maintain them
- [ ] I can choose between Mirroring, Copy job, pipelines, Dataflow Gen2 and notebooks
- [ ] I can load incrementally with change tracking, including deletes
- [ ] I can model a star schema in Fabric Warehouse and know its T-SQL limits
- [ ] I can secure data with workspace roles, item permissions, RLS, CLS, DDM, OneLake security and labels
- [ ] I can write KQL for aggregations, funnels, latest state and anomalies
- [ ] I can explain Direct Lake, framing and what makes it slow
- [ ] I can set up Git integration and promote with deployment pipelines or fabric-cicd
- [ ] I can troubleshoot pipeline, notebook, Eventhouse and capacity problems
- [ ] I can compare Fabric, Databricks and Synapse and plan a migration
- [ ] I can map every DP-700 skill to something I've done

## Practice project ideas
1. Add Cosmos DB (emulator) as a second source with its change feed into bronze.
2. Rewrite the mini project's silver and gold with PySpark (lab 04 style) so it runs unchanged in a Fabric notebook.
3. Add a KQL Real-Time Dashboard definition for lab 07's funnel and run it on a Fabric trial.

---

**Next:** [18: Fabric Runtime 2.0 and Materialized Lake Views](18-fabric-runtime-2-and-materialized-lake-views.md)
