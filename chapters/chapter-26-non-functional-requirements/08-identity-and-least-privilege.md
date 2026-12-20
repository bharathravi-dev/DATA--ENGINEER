# 08 · Identity, Least Privilege and Audit ⭐⭐

> Lab: [lab_07_access_classification_audit.py](project/labs/lab_07_access_classification_audit.py) · output: [results](project/results/labs/lab_07_access_classification_audit.txt)

## 1. Identities

| Identity | For | Rule |
|---|---|---|
| **Human users** via SSO (Entra ID, Okta, Google) | People | No local accounts. MFA. Joiners and leavers handled by HR systems automatically |
| **Groups** | Teams and roles | Grant to groups, never to individuals |
| **Service principals / managed identities / IAM roles** | Jobs, pipelines, apps | One per workload, credentials managed by the cloud (no static keys), never used by humans |

Ch 18 lesson 03 covers AWS IAM mechanics and Ch 6 covers Unity Catalog grants. This lesson is about the design.

## 2. Least privilege, by design

Least privilege means each identity has exactly the access it needs, no more, for no longer than needed.

**Role design that scales:**
- Roles describe a **job**, not a person: `analyst`, `finance_analyst`, `support_pune`, `ml_training_sp`.
- Access derives from **attributes** (data classification, purpose, region) rather than hand-written table grants. Lab 07 generates the whole policy matrix from classification plus role:

```
role                   order_id   city  amount customer_phone customer_name card_last4
analyst                   allow  allow   allow           mask          mask       deny
finance_analyst           allow  allow   allow          allow         allow      allow
support_pune              allow  allow   allow          allow         allow       deny
ml_training_sp            allow  allow   allow           mask          mask       deny
```

- Enforce it with **column masks and row filters** (Unity Catalog, Snowflake, BigQuery policy tags). Lab 07 uses DuckDB views; `support_pune` sees 325 Pune rows and no card digits.
- Masking uses a **keyed hash** (HMAC). A plain SHA-256 of a phone number can be reversed by hashing every possible number.
- **Time-bound elevation:** break-glass or just-in-time access for production fixes, logged and expiring automatically.
- **Separate environments:** dev identities have no production data access (Ch 19 lesson 08).

## 3. Audit: who read what

Every read and grant change should land in an audit log: Unity Catalog system tables, CloudTrail, Azure Monitor, Snowflake ACCESS_HISTORY. Lab 07's 90-day audit log finds three things:

```
unused grants: analyst -> ['payouts'] (no reads in 90 days): revoke
unusual read volume: lee read 40,400 rows in a day vs median 1,080: investigate
service principal misuse: human 'ravi' used ml_training_sp on day 60
```

- **Unused grants** are attack surface with no benefit. Review them quarterly and revoke automatically after N days.
- **Unusual volume** can mean data exfiltration or a broken script. Either way, look.
- **Service principal misuse** means someone has the workload's credentials. Rotate them and find out how they leaked.
- Keep audit logs in a separate, append-only account that the data team can't edit.

## 4. Common mistakes

- One shared "etl_user" with admin rights for every pipeline.
- Analysts granted the raw Bronze schema "because it's faster".
- Long-lived access keys in notebooks (lesson 09).
- Grants to individuals that survive team changes.
- PII access without a recorded purpose (DPDP and GDPR require purpose limitation; Ch 20 lesson 07).

## Interview angle
"How would you design access control for the lakehouse?" SSO and groups for people, one managed identity per workload, roles by job function, and access derived from classification and purpose using column masks and row filters. Audit logs reviewed for unused grants and anomalies, plus just-in-time elevation for production.

---

**Next:** [09 · Network, Encryption and Secrets](09-network-encryption-secrets.md)
