# 06: PII Handling: Masking, Hashing, Tokenisation, Encryption

> Personal data flows into every data platform: names, emails, phones, addresses, device ids. This lesson compares the techniques for protecting it on FoodRun's customers, shows why a plain hash is not anonymisation, and builds role-based dynamic masking.

## What you'll learn
- PII, sensitive PII, quasi-identifiers
- Masking, plain vs keyed hashing, tokenisation, field encryption with envelope keys
- Dynamic masking and row filters by role
- Minimisation and anonymisation vs pseudonymisation

**Lab:** [project/labs/lab_06_pii_protection.py](project/labs/lab_06_pii_protection.py) · output [results/labs/lab_06_pii_protection.txt](project/results/labs/lab_06_pii_protection.txt) · code [project/pii.py](project/pii.py)

---

## 1. What counts
- **Direct identifiers:** name, email, phone, government ids (Aadhaar, PAN, SSN), account numbers.
- **Quasi-identifiers:** each harmless alone, identifying together: date of birth + postcode + gender identifies most people. Device ids, IP addresses and precise locations are personal data too.
- **Sensitive data:** health, biometrics, financial data, children's data: stricter rules under most laws.
Know where each lives: classification and lineage from lesson 05.

## 2. The techniques on one customer
```
original           ishaan.patel1@example.com              +91 9823712501
masked             i***@example.com                       ********2501
sha256 (plain)     7ed9a5de33b86c54ae21...                c6f65a0ab1add1615c4c...
HMAC keyed hash    146b82a091de28f7d911...                b57fd5882394c69c7572...
token              tok_93b951fa8cbfecbd                   tok_bba4780c9c99747d
AES-GCM encrypted  P35B/QkGl+M9X+/qklr6nkMR...            6wEDFCFJmTvwFcrI+mh2hXe1...
```
| Technique | Reversible? | Joinable? | Use for |
|---|---|---|---|
| **Masking** | no (display only) | no | analysts and support screens that only need a hint |
| **Plain hash** | by guessing | yes | almost never: see section 3 |
| **Keyed hash (HMAC)** | only by guessing *with the key* | yes (same key) | pseudonymous join keys, distinct counts |
| **Tokenisation** | yes, through a vault | yes | systems that occasionally need the real value (payments, support) |
| **Encryption** | yes, with the key | no (random nonce) | storing the value for authorised readers; crypto-shredding (lesson 07) |
| **Generalisation / aggregation** | no | partly | analytics (age band instead of birth date, city instead of address) |
| **Dropping it** | – | – | the best option when the value isn't needed |

## 3. A plain hash is not anonymisation
```
attacker hashes 500 leaked emails and matches the 'anonymised' table:
  plain sha256: 500 of 500 re-identified
  HMAC (secret key): 0 of 500
```
Hashing is deterministic, so anyone with a list of candidate values (a leaked marketing list, or all ~10¹⁰ Indian mobile numbers, which a GPU hashes in minutes) can rebuild the mapping. A keyed hash (HMAC with a secret "pepper" stored in Key Vault / Secrets Manager) blocks that, as long as the key stays secret. Normalise before hashing (`lower().strip()`), or `A@x.com` and `a@x.com` won't join.

Legally, hashed and tokenised data is **pseudonymised**, still personal data under GDPR and India's DPDP Act, because whoever holds the key or vault can re-identify. True **anonymisation** (aggregates, k-anonymity, differential privacy) is hard and takes it out of scope.

**Joins still work** on keyed hashes: the lab joined 1,000 orders to customers on the hashed email with no raw email in either table.

## 4. Envelope encryption
Encrypting data directly with a master key doesn't scale (every byte would go through the KMS). Instead:
1. Generate a **data encryption key (DEK)** locally, encrypt the data with it (AES-256-GCM).
2. Ask the KMS to encrypt ("wrap") the DEK with the **key encryption key (KEK)**, which never leaves the KMS/HSM.
3. Store the wrapped DEK next to the data. To read, ask KMS to unwrap it (permission-checked and audited).
[pii.py](project/pii.py) shows this with a local stand-in `Kms`. AWS KMS, Azure Key Vault and GCP KMS do exactly this for S3/ADLS/GCS server-side encryption, and you can use them for field-level encryption too (AWS Encryption SDK, Tink). Rotating the KEK only re-wraps DEKs; the data isn't re-encrypted.

## 5. Dynamic masking by role
Rather than keeping masked copies of tables, mask at query time based on who's asking:
```
as analyst      : [(1, 'i***@example.com'), (2, 's***@example.com')]
as support_lead : [(1, 'ishaan.patel1@example.com'), (2, 'sneha.singh2@example.com')]
```
The lab uses a secure view over the base table. Real platforms:
```sql
-- Unity Catalog column mask and row filter
CREATE FUNCTION mask_email(e STRING) RETURN
  CASE WHEN is_account_group_member('support') THEN e ELSE regexp_replace(e, '^[^@]+', '***') END;
ALTER TABLE customers ALTER COLUMN email SET MASK mask_email;

CREATE FUNCTION city_filter(city STRING) RETURN is_account_group_member('admins') OR city = 'Pune';
ALTER TABLE orders SET ROW FILTER city_filter ON (city);
```
Snowflake has masking and row access policies; BigQuery has policy tags with masking rules; Lake Formation has column/row/cell-level filters and LF-tags; Purview has data access policies. **Tag-based policies** ("mask every column tagged PII.email for everyone outside group support") scale far better than per-table rules, which is why classification (lesson 05) matters.

## 6. Design principles
- **Minimise:** don't ingest columns nobody needs. Every PII column is a liability (breach scope, erasure cost).
- **Protect early:** hash or tokenise in bronze→silver; keep raw PII in a restricted zone with short retention.
- **Separate keys from data:** peppers and DEKs in a KMS/secret manager, different access from the data.
- **Non-prod gets synthetic or masked data,** never raw production PII (Ch 19 lesson 08).
- **Logs and errors:** never log raw PII; quarantine tables and dead-letter queues contain it too.
- **Audit:** who read unmasked PII, when (UC system tables, CloudTrail, Purview audit).

## 7. Interview answer
> "I classify PII on ingest and minimise what we keep. For joins I use keyed hashes with a pepper from the secret manager, because plain hashes of emails or phone numbers are trivially reversible with a dictionary: in my lab 500 of 500 were re-identified. Values someone legitimately needs back are tokenised or field-encrypted with envelope encryption through KMS. Analysts see dynamically masked columns through tag-based policies like Unity Catalog column masks or Lake Formation LF-tags, and non-prod gets synthetic data. Hashed data is still pseudonymous personal data, so it stays in scope for erasure."

---

**Next:** [07: GDPR, DPDP and the Right to Be Forgotten in a Lakehouse](07-gdpr-dpdp-right-to-be-forgotten.md)
