# 06: Enterprise ingestion: Excel, legacy files, SFTP, SAP and Salesforce

> **Goal:** load the messy files real companies send, and prove nothing was lost. Lab: [project/ingestion/](project/ingestion/) (`python ingestion/make_messy_files.py`, `python ingestion/sftp_pull.py`).

## 1. Why this matters
Courses ingest clean Parquet and Kafka topics. Jobs at banks, retailers and logistics companies also mean: a partner's Excel report every morning, a cp1252 CSV from a 20-year-old system, a mainframe fixed-width settlement file, an SFTP folder, and exports from SAP and Salesforce. These files break pipelines in quiet ways: a row skipped, a total doubled, a "Café" turned into "CafÃ©". The fix is always the same pattern: **parse defensively, then reconcile against the file's own totals.**

## 2. Excel reports made for humans
[make_messy_files.py](project/ingestion/make_messy_files.py) writes a realistic partner workbook: title rows, a two-row merged header, blank rows, subtotal rows, a Grand Total, a footnote, dates that are sometimes Excel dates and sometimes `05/12/2026` text, amounts that are sometimes numbers and sometimes `"1,234.50"`.

[parse_excel.py](project/ingestion/parse_excel.py) handles it in seven steps:
1. **Pick the sheet by name**, not position (people add sheets).
2. **Find the header row by its words** (`id`, `date`, `city`), not by row number (people add title rows).
3. **Flatten the merged header.** openpyxl stores a merged cell's value only in its first cell, so carry the group name right: `Amount (INR)` over `Gross` becomes `amount_inr_gross`.
4. **Drop blank, subtotal and footnote rows**, and count each kind.
5. **Dates: one rule for the whole file.** `05/12/2026` is 5 December in India and 12 May in the US. Decide day-first from the partner contract; never guess per row.
6. **Amounts:** strip `,` and `₹`.
7. **Reconcile:** the parsed rows must add up to the report's own Grand Total.

Real output:
```
Excel: 101 orders kept; skipped {'blank': 14, 'subtotal': 3, 'footnote': 1}; parsed total 139,225.73 vs Grand Total 139,225.73
```
If the subtotals had not been dropped, the parsed total would be about double, and the reconciliation would catch it. That is the point: **the check catches the mistakes you did not think of.** Exercise 5 shows the parser failing on a partner that writes "TOTAL (all outlets)" instead of "Grand Total", and the fix (a configurable `total_pattern`).

Other Excel tips:
- `load_workbook(path, data_only=True)` returns formula **results**. Without it you get `=SUM(E8:E40)`. If the file was produced by a program and never opened in Excel, the cached results may be empty: ask the partner for values, or recompute.
- Hidden sheets, hidden rows and filtered views are still in the file. Decide whether to read them.
- `.xls` (old binary format) needs `xlrd`; `.xlsb` needs `pyxlsb`. Ask for `.xlsx` or CSV in the contract.

## 3. Legacy CSV
[parse_legacy.py](project/ingestion/parse_legacy.py):
- **Decode explicitly.** Try UTF-8 (with BOM), then cp1252. Reading cp1252 bytes as UTF-8 either crashes or silently gives mojibake. Store the encoding you used.
- **Sniff the delimiter** (`csv.Sniffer`), but check it: many European and Indian banking exports use `;` with decimal commas (`1.234,50`).
- **Free text leaks secrets.** Two refund reasons contained a card number; the mini project masks them with lesson 04's Luhn scanner before anything is stored.

Real output: `Legacy CSV: encoding cp1252, delimiter ';', 60 refunds, 2 card numbers masked in free text`.

## 4. Fixed-width mainframe files
No delimiters. A **layout** (on mainframes, a COBOL **copybook**) says which character positions hold each field:
```python
LAYOUT = [("rec_type", 1, 1), ("txn_id", 2, 12), ("merchant_id", 14, 8), ("txn_date", 22, 8),
          ("amount_paise", 30, 12), ("sign", 42, 1), ("currency", 43, 3)]
```
Things to know:
- **Header (H) and trailer (T) records** carry the business date, record count and control total. Check both. A missing trailer means a truncated file.
- **Amounts in the smallest unit** (paise, cents) with an implied decimal point and a separate or trailing sign. Never parse money as float from these; use integers until the end.
- Real mainframe files are often **EBCDIC** (decode with `cp037` or similar) and may use **COMP-3 packed decimals**, which need a copybook-aware reader (e.g. Cobrix for Spark). The lab's file is ASCII to keep it readable.

Real output: `Fixed-width: business date 20261215, 120 records, total INR 271,935.23`, with trailer count and total both matching. Exercise 6 adds quarantine for broken records.

## 5. SFTP done properly
SFTP is still how many banks, insurers and payment partners send files. [sftp_pull.py](project/ingestion/sftp_pull.py) starts a real SFTP server in-process (asyncssh) and pulls from it the way production jobs should:
| Rule | Why |
|---|---|
| Key authentication and a **pinned host key** (`known_hosts`) | "Accept any host key" lets anyone in the middle impersonate the partner |
| A **manifest** of files already loaded (name, size, hash, status) | Re-running the job does not load a file twice |
| Skip files whose **size is still changing** | The partner may still be uploading |
| Download to `.part`, check the partner's **`.sha256` sidecar**, then **rename atomically** | No reader ever sees a half file; corruption is caught |
| Never delete from the partner's server unless the contract says so | Their side may be the only copy |

Real output:
```
{'pulled': ['legacy_refunds.csv', 'partner_orders_2026-12.xlsx', 'settlement_20261215.dat'], ...}
{'pulled': [], 'skipped_known': [... 3 files ...], ...}                                    # second run
{'skipped_unstable': ['partner_orders_2026-12-16.xlsx'], 'bad_checksum': ['settlement_20261216.dat']}
{'unknown_host_key': 'refused (HostKeyNotVerifiable)'}
```
In the cloud you often do not run SFTP servers yourself: AWS Transfer Family, Azure Blob Storage SFTP, or a managed connector lands files straight into object storage, and an event starts the pipeline. The same rules (manifest, checksum, atomic publish) still apply.

## 6. SAP and Salesforce (patterns, NOT RUN here)
**SAP** (ERP: finance, supply chain, HR):
- Do not query SAP's database tables directly; licences and support usually forbid it, and table names like `VBAK`/`VBAP` (sales orders) need SAP knowledge.
- Common routes: **SAP ODP / CDS views** through a connector (Azure Data Factory's SAP CDC connector, AWS AppFlow, Fivetran, SAP Datasphere replication flows), or **SAP Business Data Cloud / Datasphere** sharing data with Databricks or Snowflake.
- Expect delta (change) extraction, German abbreviations, and fiscal calendars that differ from the normal calendar.

**Salesforce** (CRM):
- **Bulk API 2.0** for large extracts (asynchronous jobs, CSV results); the REST API for small ones. Respect API limits per 24 hours.
- Use `SystemModstamp` or `LastModifiedDate` for incremental pulls, and query deleted records separately (`queryAll`) or you never see deletes.
- Managed options: Salesforce Data Cloud zero-copy sharing with Snowflake/Databricks/BigQuery, Fivetran, AppFlow, ADF.

**Report exports and email attachments:** if a business process emails a report, replace the email with a shared drop folder or API as soon as you can. Until then, pull from a dedicated mailbox with a manifest, exactly like SFTP.

## 7. The ingestion checklist
1. Contract first: format, encoding, delimiter, date format, total row wording, time zone, delivery time, resend process.
2. Land the raw file unchanged (bronze), with its hash and arrival time.
3. Parse defensively; count every skipped row by reason.
4. Reconcile against the file's own totals; quarantine bad records; hold the file if totals do not match.
5. Mask secrets in free text before storing.
6. Publish only after all checks pass (write-audit-publish, Chapter 31).
7. Alert the partner contact, not just your team, when their file fails.

## 8. Check yourself
- Why find the Excel header row by its words instead of its row number?
- The fixed-width trailer says 120 records and you parsed 119. What do you do with the 119?
- Name three things a production SFTP pull does that `sftp get *` does not.

---

**Next:** [07: Mini project: FoodRun partner intake](07-mini-project-partner-intake.md)
