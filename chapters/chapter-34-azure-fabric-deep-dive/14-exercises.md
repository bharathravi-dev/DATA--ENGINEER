# 14: Exercises

Start the stack (`cd project && infra/up.sh`) first. Exercises 1–6 have code-checked answers in [project/solutions/solutions.py](project/solutions/solutions.py) (output in [results/solutions_output.txt](project/results/solutions_output.txt)); 7–11 are written answers in [15-solutions.md](15-solutions.md); 12 needs an Azure or Fabric trial. Lesson 18 has three more short exercises (Try it); their answers are in [15-solutions.md](15-solutions.md#18-runtime-20-and-lake-views).

| # | Level | Exercise | Lesson |
|---|---|---|---|
| 1 | 🟢 | T-SQL: top 2 SKUs by units for each city, using `ROW_NUMBER()`. Break ties by SKU name. | 06 |
| 2 | 🟡 | T-SQL: delivered revenue and percentage share by city for IST dates 1–7 December. Timestamps are stored in UTC; use `AT TIME ZONE`. | 06 |
| 3 | 🟢 | KQL: delivered orders and revenue per **IST** day. | 07 |
| 4 | 🟢 | KQL: the three busiest IST hours by orders placed. | 07 |
| 5 | 🟡 | Someone ran `UPDATE orders SET status = 'cancelled'` with no WHERE on a Delta table. Undo it. | 04 |
| 6 | 🟡 | T-SQL: a `finance` role that reads every customer row, sees phone numbers masked, and cannot write. | 06, 09 |
| 7 | 🟡 | Pick and justify: Mirroring, Copy job, pipeline + notebooks, or Dataflow Gen2, for (a) 3 Azure SQL tables needed in near real time, (b) 400 on-prem SQL Server tables nightly, (c) a finance analyst cleaning a monthly Excel file, (d) 50 GB/day of nested JSON from an API. | 05 |
| 8 | 🟡 | Design the workspaces, roles and item permissions for FoodRun (engineers, analysts, regional managers, finance, support) across dev/test/prod. | 09, 10 |
| 9 | 🔴 | FoodRun runs everything on one F64. Every morning at 9 AM reports slow down and notebooks queue. Diagnose and give four fixes, cheapest first. | 01, 10 |
| 10 | 🔴 | Design FoodRun's real-time "payment outage" alert: from app events to a Teams message within 2 minutes, with the KQL and the components. | 03, 07 |
| 11 | 🔴 | FoodRun is moving from Synapse dedicated pools + ADF to Fabric. Write a migration plan: inventory, order of moves, what needs rewriting, how you prove numbers match, and how you cut over. | 05, 06, 11 |
| 12 | 🔴 | (Trial) Run `azure_real/00_setup.sh`, then in a Fabric trial create a lakehouse, run `fabric_notebook.py`, create a warehouse and run `warehouse.sql`, and an Eventhouse with `eventhouse.kql`. Compare the numbers with the local labs. Clean up with `99_cleanup.sh`. | all |

---

**Next:** [15: Solutions](15-solutions.md)
