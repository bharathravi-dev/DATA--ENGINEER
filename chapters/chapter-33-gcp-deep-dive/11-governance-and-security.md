# 11: Governance and Security on GCP

> Who can see which rows and columns, where data may live, how it's encrypted, what it means and where it came from. On GCP that's IAM, BigQuery row and column security, VPC Service Controls, Cloud KMS, and Dataplex.

**Real:** [gcp_real/00_setup.sh](project/gcp_real/00_setup.sh) (service accounts and IAM), [gcp_real/bigquery.sql](project/gcp_real/bigquery.sql) (row access policy), [gcp_real/terraform/main.tf](project/gcp_real/terraform/main.tf)

---

## 1. Access in layers
| Layer | Control | FoodRun example |
|---|---|---|
| Project / dataset | IAM roles | Analysts get `dataViewer` on `mart`, nothing on `raw` |
| Table / view | IAM on tables; **authorized views** and **authorized datasets** | A view in `share` exposes order counts, not customers |
| Row | **Row access policies** (`CREATE ROW ACCESS POLICY ... FILTER USING (...)`) | South managers see Chennai and Bengaluru only |
| Column | **Policy tags** from a taxonomy + Fine-Grained Reader role; **dynamic data masking** (hash, nullify, last four, custom routine) | `phone` masked to `XXXXXX1234` except for the support role |
| Perimeter | **VPC Service Controls** | Data can't be copied from the prod project to a personal project, even by someone with access |
| Encryption | Google-managed by default; **CMEK** with Cloud KMS when policy requires | Revoking the key makes the data unreadable |
| Location | Organization policy `gcp.resourceLocations` | Payment data only in India regions |

Design rules: grant to Google groups; one service account per pipeline; no service account keys (Workload Identity Federation for CI and other clouds); separate prod and dev projects; audit with Cloud Audit Logs (Data Access logs for BigQuery are on by default).

## 2. Dataplex (Knowledge Catalog)
Google has grouped its governance features under Dataplex, presented since 2026 as **Knowledge Catalog**. The parts a data engineer uses:
| Part | Does |
|---|---|
| Catalog / search | Every BigQuery table, GCS asset, Pub/Sub topic and more, searchable with business metadata (aspects, glossary terms) |
| Data profiling | Column statistics, null rates, distinct counts, automatically |
| **Data quality scans** | Rules (non-null, range, uniqueness, SQL) on a schedule, results in BigQuery, alerts on failure |
| Lineage | Table- and column-level lineage from BigQuery jobs, Dataflow, Composer, Dataproc (OpenLineage compatible) |
| Data products / domains | Group assets for a data mesh (Ch 25) |
Names in this area change often; check the current Dataplex docs before an interview.

## 3. Sensitive data
- **Sensitive Data Protection** (formerly Cloud DLP) scans BigQuery and GCS for PII (phones, Aadhaar, PAN, cards), and can de-identify (mask, tokenize, format-preserving encryption) in pipelines.
- Keep raw PII in a restricted dataset; publish pseudonymised keys (`customer_sk`) to marts (Ch 20, Ch 26).
- Deletion requests (DPDP Act 2023 in India, GDPR): know every table that holds a customer's data (catalog + lineage), delete by key, and remember time travel keeps deleted rows for up to 7 days.

## 4. A checklist for a new GCP data platform
- [ ] Projects per environment under folders; billing export to BigQuery; budgets with alerts
- [ ] Groups for roles; no basic roles; one service account per pipeline; no keys
- [ ] Datasets per layer with IAM; row access and policy tags on PII
- [ ] Organization policies: resource locations, no public buckets, no external IPs, uniform bucket access
- [ ] VPC Service Controls around prod data projects
- [ ] CMEK where required; Secret Manager for credentials
- [ ] Dataplex catalog, quality scans on gold tables, lineage on
- [ ] Audit logs kept and reviewed; alerts on IAM changes

## Check yourself
1. A row access policy and an authorized view can both hide rows. When would you pick each?
2. Someone with legitimate read access copies a table to their personal project. What would have stopped it?
3. Where do data quality rules live on GCP if you don't use Great Expectations or dbt tests?

---

**Next:** [12: Operational Stores: Bigtable, Spanner, Firestore, AlloyDB](12-operational-stores-bigtable-spanner.md)
