# 07: Mini project: FoodRun partner intake

> Messy enterprise files in, trusted tables out, with proof. Uses lessons 02, 04 and 06. Code: [project/mini_project/foodrun_partner_intake.py](project/mini_project/foodrun_partner_intake.py).

## The story
FoodRun has started working with a restaurant group, a refund system from an acquired company, and a payment partner. Every morning they drop three files on an SFTP server:
- `partner_orders_2026-12.xlsx`: the restaurant group's order report, made for humans
- `legacy_refunds.csv`: cp1252, `;`-separated, decimal commas, free-text refund reasons
- `settlement_20261215.dat`: a fixed-width settlement file with header and trailer

Finance wants the data in the warehouse by 9 a.m. Compliance says no card number may be stored anywhere. Audit wants to know who loaded what, when, and which checks passed.

## What you build
| Step | What | Lesson |
|---|---|---|
| 1. Pull | SFTP with a pinned host key, a manifest, stable-size and checksum checks, atomic rename | 06 |
| 2. Parse | Excel (header detection, merged header, subtotals), legacy CSV (encoding, delimiter), fixed-width (layout, trailer) | 06 |
| 3. Reconcile | Excel vs its Grand Total; fixed-width vs trailer count and amount | 06 |
| 4. Protect | Find card numbers in free text with Luhn, mask them before storing | 04 |
| 5. Load | Polars frames into DuckDB through Arrow, with a `load_id`, only if every check passed (write-audit-publish) | 02 |
| 6. Evidence | A hash-chained load log and a Markdown report | 04 |

## Run it
```bash
cd project
.venv/bin/python mini_project/foodrun_partner_intake.py
```
Real output (also in [results/intake_report.md](project/results/intake_report.md)):
```
- SFTP pulled 3 files; second pull skipped 3 already-loaded files; a still-uploading file was skipped
  (['partner_orders_2026-12-16.xlsx']); a corrupted file was rejected (['settlement_20261216.dat']);
  unknown host key: refused (HostKeyNotVerifiable)
- Excel: 101 orders kept; skipped {'blank': 14, 'subtotal': 3, 'footnote': 1}; parsed total 139,225.73 vs Grand Total 139,225.73
- Legacy CSV: encoding cp1252, delimiter ';', 60 refunds, 2 card numbers masked in free text
- Fixed-width: business date 20261215, 120 records, total INR 271,935.23

## Checks
- [x] excel reconciles to Grand Total
- [x] settlement trailer count
- [x] settlement trailer amount
- [x] no card numbers stored
- [x] order ids unique

**PUBLISHED**

| city | orders | net INR |
|---|---:|---:|
| Bengaluru | 38 | 49,413.54 |
| Chennai | 29 | 41,551.26 |
| Hyderabad | 34 | 39,631.12 |
```

## Break it on purpose (do all four)
1. In `make_messy_files.py`, change one detail amount so the Excel no longer matches its Grand Total. Expected: the check fails and the report says **NOT PUBLISHED**; no table changes.
2. Remove the `redact_text` loop. Expected: "no card numbers stored" fails.
3. Delete the last line (the trailer) of the `.dat` file before parsing. Expected: `parse_fixed` raises "missing header or trailer record".
4. Run the script twice. Look at `SELECT load_id, COUNT(*) FROM partner_orders GROUP BY 1` in `data/intake.duckdb`. Each run has its own `load_id`. How would you make a rerun of the **same file** replace its rows instead of adding them? (Hint: key the load on the file's hash from the manifest, and use `DELETE ... WHERE source_hash = ?` then `INSERT` in one transaction, or `MERGE`.)

## Extend it (stretch)
- Write the three tables as Delta with `deltalake` (Chapter 20) instead of DuckDB.
- Wrap the six steps as Dagster assets with an asset check per reconciliation (lesson 05).
- Add a quarantine table for rejected records with the reason (exercise 6).
- Store the load log's latest hash in a separate place (a different file, or an S3 Object Lock bucket) so a rewrite of the whole chain is caught.

## What to say in an interview
"I built an intake pipeline for partner files: Excel reports with merged headers and subtotals, a cp1252 CSV and a fixed-width settlement file over SFTP. Every file is reconciled against its own control totals, card numbers in free text are masked with a Luhn scan before storage, and nothing is published unless all checks pass. Loads carry a load id and go into a hash-chained log, so audit can see who loaded what and which checks passed."

---

**Next:** [08: Exercises](08-exercises.md)
