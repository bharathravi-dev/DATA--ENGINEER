# 04: Regulated domains: payments, health, finance, banking and privacy law

> **Goal:** know what PCI DSS, HIPAA, SOX, RBI rules, India's DPDP Act and GDPR ask of a data pipeline, and build the core controls in code. Lab: [project/compliance/](project/compliance/) (`python compliance/lab.py`).
>
> This lesson teaches engineering patterns, not legal advice. Real projects have a compliance team and an assessor; your job is to build systems that make their evidence easy.

## 1. Why this matters
- Banks, insurers, payment companies, hospitals and big consumer apps are the largest employers of data engineers in India and abroad. Their interviews always include "how would you handle card numbers / patient data / an audit?"
- Rules turn into concrete pipeline features: masking, tokenization, retention, deletion, data residency, access logs, approvals. An architect who designs these in from day one saves months.

## 2. The map
| Rule | Applies to | What it protects | Data engineering impact |
|---|---|---|---|
| **PCI DSS v4.0.1** | Anyone storing, processing or sending card data | Card numbers (PAN), CVV, PIN | Never store CVV; make PAN unreadable; shrink scope with tokenization; log access |
| **HIPAA** (US) | Health providers, insurers and their vendors ("business associates") | Protected health information (PHI) | De-identify for analytics; minimum necessary access; BAA with every cloud vendor |
| **SOX** (US-listed companies and their subsidiaries) | Financial reporting | Accuracy of the numbers in financial statements | Change control, separation of duties, tamper-evident logs, reconciliations for in-scope pipelines |
| **RBI payment data storage** (India) | Payment system operators | Payment data | Store payment data only in India |
| **DPDP Act 2023 + Rules 2025** (India) | Anyone processing digital personal data of people in India | Personal data | Consent and purpose, erasure, breach notice, security safeguards |
| **GDPR** (EU) | Processing data of people in the EU | Personal data | Lawful basis, erasure, transfers outside the EU, 72-hour breach notice |

## 3. Payments: PCI DSS
**Current version: v4.0.1** (published June 2024). v4.0 was retired at the end of 2024 and the "future-dated" requirements became mandatory on **31 March 2025**, so everything below applies now.

The rules a data engineer meets:
- **Sensitive authentication data** (CVV, full magnetic track, PIN) must **never be stored** after authorisation, not even encrypted, not even in logs (requirement 3.3).
- **PAN must be unreadable wherever it is stored** (3.5.1): tokenization, truncation, strong encryption, or keyed hashes. Plain hashes of card numbers can be brute-forced (there are only about 10^9 possibilities once you know the first 6 and last 4 digits), which is why v4 requires keyed hashes.
- **Display at most the first 6 and last 4** digits unless the person has a business need (3.4.1).
- **Scope:** every system that stores, processes or can reach card data is "in scope" for the audit. The best design keeps card data out of the data platform entirely.

### The lab
[compliance/pci.py](project/compliance/pci.py) finds card numbers in free text with the **Luhn check** (the checksum all card numbers pass), masks them, and runs a tiny **token vault**:

```python
v = Vault()
tok = v.tokenize("4111111111111111")       # random token, keeps last 4, FAILS Luhn on purpose
v.detokenize(tok, who="analyst.priya", roles={"analyst"})            # PermissionError
v.detokenize(tok, who="settlement.job", roles={"payments-settlement"})  # ok, and logged
```
Real output ([results/compliance.txt](project/results/compliance.txt)):
```
PCI tickets: 2000 tickets, 112 card numbers found with Luhn; a 'long digit string' rule flags 143 tickets (fake order ids too); after redaction 0 remain
PCI tokens: 1000 payments -> 4 distinct tokens for 4 distinct cards; tokens passing Luhn: 0; last 4 kept: True
  detokenize as analyst: refused (analyst.priya may not detokenize)
```
Design points to say out loud:
- **Tokens fail Luhn**, so a token can never be mistaken for a real card by a scanner or a downstream system.
- **The same card gives the same token** (an HMAC index finds the existing token), so analysts can still count distinct cards and join on the token.
- **Only the vault is in PCI scope.** The lakehouse holds tokens, so it is out of scope. In production the vault is a managed service (your payment processor's tokens, or a cloud HSM-backed service), not a SQLite table.
- **Free text is where card numbers leak**: support tickets, chat logs, "notes" columns. Scan them at ingestion (the Luhn check cuts false positives: the naive "13–19 digits" rule flagged 143 tickets here, many only because of long order ids, while Luhn found the 112 real card numbers).

## 4. Health: HIPAA
- **PHI** = health information linked to a person. Analytics teams should get **de-identified** data unless they truly need more ("minimum necessary").
- Two legal ways to de-identify: **Safe Harbor** (remove 18 kinds of identifiers, 45 CFR 164.514(b)(2)) or **Expert Determination** (a statistician certifies the risk is very small).
- Safe Harbor highlights: remove names, contact details, record numbers and similar; keep only the **year** of dates; ages over 89 become "90+"; ZIP codes keep only the first 3 digits, and become **000** where that 3-digit area has 20,000 people or fewer.
- Every cloud service that touches PHI needs a **Business Associate Agreement** (BAA). Check that the specific service is on the provider's HIPAA-eligible list; not every service is.

### Safe Harbor is a checklist, not a guarantee
[compliance/hipaa.py](project/compliance/hipaa.py) applies Safe Harbor, then measures **k-anonymity**: the size of the smallest group of people who share the same remaining attributes (age, ZIP3, year). Real output:
```
HIPAA: removed/replaced ['dob', 'email', 'mrn', 'name', 'order_date', 'phone', 'street', 'zip']; restricted ZIP3 rows set to 000: 101
  k-anonymity on (age, zip3, year): k=1 with exact age; k=1 after 10-year age bands (21 groups still smaller than 5)
  suppress rows in groups under 5: 60 of 400 rows withheld -> k=5
```
A legally de-identified table still had people who were the only one of their age in their ZIP3: k=1 means someone who knows those facts can find that person. Generalise more (wider bands, drop ZIP3) or suppress small groups. Exercise 4 compares strategies by how much data each one throws away.

## 5. Finance: SOX
SOX section 404 makes management attest that controls over financial reporting work, and an auditor tests them. If a pipeline feeds revenue, payouts or the general ledger, it is **in scope**. Auditors test **IT general controls (ITGCs)**:
| ITGC | What it means for a pipeline | Evidence |
|---|---|---|
| Access management | Only named people can change prod jobs or data; access reviews every quarter | Role grants, review sign-offs |
| Change management | Every prod change has a ticket, review and approval by someone other than the author | PR approvals, deploy logs linked to tickets |
| Separation of duties (SoD) | The author does not approve or deploy their own change | Who wrote / approved / deployed |
| Operations | Failed jobs are noticed and fixed; reconciliations run | Alerts, run history, recon reports |

[compliance/audit_log.py](project/compliance/audit_log.py) keeps a **hash-chained change log** (each entry stores the hash of the previous one) and checks SoD. Real output:
```
SOX: chain intact before edit: True
  after editing entry 1's approver: broken at entries [1]
  after also recomputing entry 1's hash: broken at entries [2] (the next link no longer matches)
  SoD: #1 hotfix fx rates: approved by its own author/deployer (ravi)
  SoD: #3 late adjustment: no change ticket
```
Someone who edits a past entry must rewrite every later entry, which a separate copy of the latest hash (or a WORM bucket such as S3 Object Lock, or a ledger table) will catch. Reconciliation (rows and totals in = rows and totals out) is the other SOX habit; the mini project does it for every file.

## 6. Banking in India: RBI
- **Payment data localisation (RBI, April 2018):** payment system operators must store the full payment data **only in India**. Processing abroad is allowed if the data is deleted abroad and brought back to India within a short window (RBI's 2019 FAQ says 24 hours). For a data engineer: pick Indian cloud regions (Mumbai, Hyderabad, Pune, Delhi) for these datasets, keep backups and DR copies in India too, and check that no replication, log export or SaaS tool quietly copies payment data abroad.
- **Outsourcing and cloud:** RBI's IT outsourcing directions require the regulated entity to keep control, audit rights and data access when using cloud providers.
- Check the current RBI master directions for your entity type; this area changes.

## 7. Privacy law: India's DPDP Act and GDPR
| Topic | DPDP Act 2023 + DPDP Rules 2025 (India) | GDPR (EU) |
|---|---|---|
| Status | Act passed August 2023; Rules notified 14 November 2025 with phased compliance over 18 months (so mostly by May 2027) | In force since May 2018 |
| Basis for processing | Consent (clear, specific, withdrawable) or listed "legitimate uses" | Six lawful bases (consent, contract, legitimate interest, ...) |
| Roles | Data fiduciary, data processor, data principal; consent managers | Controller, processor, data subject |
| Erasure | Erase when the purpose is served or consent is withdrawn | Right to erasure |
| Breach notice | Tell affected people without delay and the Data Protection Board (the Rules ask for a detailed report within 72 hours) | Supervisory authority within 72 hours |
| Cross-border | Allowed except to countries the government restricts | Only with adequacy, SCCs or similar |
| Big players | "Significant data fiduciaries": DPO, audits, impact assessments | DPIAs, DPO in many cases |
| Penalties | Up to ₹250 crore per breach of security safeguards | Up to €20M or 4% of global turnover |

### Patterns that make privacy law workable
- **Classify and tag columns** (PII, sensitive, payment) in the catalog. Masking policies and access rules then follow tags, not table names (Unity Catalog tags, Snowflake tag-based masking, BigQuery policy tags).
- **Keep a person-to-data map:** which tables hold data about a customer, by which key. You cannot erase what you cannot find.
- **Erasure in an append-only lake:** a Delta/Iceberg `DELETE` writes new files, but old files and time travel still hold the data until `VACUUM`/snapshot expiry. Run erasure → compaction → vacuum within the deadline, and remember backups.
- **Crypto-shredding:** encrypt each person's sensitive fields with their own key; deleting the key "erases" the data everywhere, including backups (Chapter 26 lab 08 envelope encryption).
- **Purpose and retention as metadata:** a `retention_days` per table and a job that enforces it.
- **Residency:** region per dataset, enforced by policy-as-code (Chapter 27's OPA gate can reject a bucket outside allowed regions).

## 8. Check yourself
- Why does tokenization shrink PCI scope but encryption alone does not always?
- A table passes Safe Harbor. Why might it still identify someone?
- An engineer fixes a prod bug at 2 a.m. and deploys it alone. Which SOX control is broken, and what would an emergency-change process look like?
- A customer withdraws consent. List every place in a lakehouse where their data may still exist.

---

**Next:** [05: Other orchestrators and transform tools: Dagster, Prefect, Kestra, SQLMesh, dbt Fusion](05-other-orchestrators-and-transform-tools.md)
