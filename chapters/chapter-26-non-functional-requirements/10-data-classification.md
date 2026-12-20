# 10 · Data Classification Driving Access Rules ⭐

> Lab: [lab_07_access_classification_audit.py](project/labs/lab_07_access_classification_audit.py) (parts 1–3)

## 1. A small, clear scheme

| Level | Meaning | FoodRun examples | Default handling |
|---|---|---|---|
| **Public** | Safe to publish | City list, cuisine types | Anyone |
| **Internal** | Business data, low harm if leaked | Order counts, amounts, restaurant ids | All employees with a role |
| **Confidential** | Harmful if leaked, includes most **PII** | Customer name, phone, address; rider earnings | Need-to-know roles; masked for others |
| **Restricted** | Severe harm, regulated | Card data, government IDs, bank accounts, health data | Named roles, purpose recorded, extra controls (tokenisation, separate storage) |

Keep it to four levels. Schemes with eight levels don't get applied consistently. **PII** is a flag on top of the level, because privacy law (DPDP, GDPR) adds purpose limitation, retention limits and erasure duties (Ch 20 lessons 06–07).

## 2. Classification drives everything else

Once a column is classified, every control follows automatically. Lab 07 generates the access matrix from `CATALOG` + `ROLES`; adding a new column means classifying it once.

| Control | Driven by classification |
|---|---|
| Who can read | Role clearance ≥ level (lesson 08) |
| Masking | PII without a recorded purpose → keyed-hash mask |
| Encryption | Restricted → per-subject keys, tokenisation (lesson 09) |
| Retention | PII → deleted or anonymised after N days (Ch 20) |
| Sharing | Confidential and above never leaves the company without a contract (Ch 25 lesson 11) |
| Environments | No confidential data in dev; use synthetic or masked copies |
| Data products | Descriptors must flag PII columns (Ch 25 lab 03's policy check) |

## 3. How classification gets done

- **At creation:** the data product descriptor or table definition must declare it. CI fails without it (policy as code, Ch 27).
- **Automated discovery:** scanners (Microsoft Purview, Google Cloud DLP, Macie, Unity Catalog's data classification) suggest tags from column names and content patterns. A human confirms. ⚠️ VERIFY tool names and features.
- **Tags in the catalog:** Unity Catalog tags, BigQuery policy tags and Snowflake tags attach the level to columns, and masking policies key off the tags.
- **Review:** the data owner reviews classification when the schema changes. Data stewards (Ch 27) audit samples.

## 4. Pitfalls

- **Free-text columns** (support notes, delivery instructions) contain PII even if the column is called `notes`. Classify them as confidential by default.
- **Joins create sensitivity.** Pseudonymised order history plus location can identify a person. Classify derived tables, not just sources.
- **Logs and DLQs** hold raw payloads. Classify and protect them like the source (lesson 07).

## Interview angle
"How do you control access to PII at scale?" Use a four-level classification plus a PII flag, applied as catalog tags at creation and confirmed after automated discovery. Every control derives from the tags: grants, masks, encryption, retention and sharing. Call out free text, derived joins and logs as the places PII hides.

---

**Next:** [11 · Cost Architecture 1: Unit Economics, Tagging, Showback and Chargeback](11-unit-economics-showback.md)
