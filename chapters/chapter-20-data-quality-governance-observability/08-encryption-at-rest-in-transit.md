# 08: Encryption at Rest and in Transit

> Encryption is the baseline control every security review asks about. This lesson explains what "encrypted at rest" and "in transit" actually protect against, how keys are managed on each cloud, and what a data engineer configures for storage, Spark, Kafka and databases.

## What you'll learn
- Threats each layer covers (and doesn't)
- Server-side encryption options: provider-managed, customer-managed keys (CMK), customer-provided keys
- TLS for every hop: storage, JDBC, Kafka, Spark
- Key management, rotation and access separation

No lab of its own: lab 06 implemented envelope encryption with AES-GCM, and Ch 18's Terraform/IAM labs set bucket encryption. Configuration snippets below are ⚠️ NOT RUN (they need real cloud accounts).

---

## 1. What each layer protects against
| Layer | Protects against | Doesn't protect against |
|---|---|---|
| **At rest** (disk/object encryption) | stolen disks, decommissioned hardware, some storage-layer bugs | anyone with valid read permission: the service decrypts for them transparently |
| **In transit** (TLS) | eavesdropping and tampering on the network | a compromised endpoint |
| **Field / client-side** (lesson 06) | admins and services that can read the table but shouldn't see the value | the application holding the key |
| **Access control** (IAM, UC grants) | unauthorised users | authorised users misusing access (that's what audit is for) |
At-rest encryption is necessary but rarely sufficient; most breaches use valid credentials. Least privilege and audit matter more.

## 2. At rest on each cloud
| | AWS | Azure | GCP |
|---|---|---|---|
| Object storage default | S3 SSE-S3 (AES-256) on by default since 2023 | Storage Service Encryption with Microsoft-managed keys, always on | Google-managed keys, always on |
| Customer-managed key | SSE-KMS with a KMS key (+ S3 Bucket Keys to cut KMS calls) | Customer-managed key in Key Vault / Managed HSM | CMEK in Cloud KMS |
| Customer-provided key | SSE-C (you send the key per request) | Customer-provided key per request | CSEK |
| Warehouses / DBs | Redshift, RDS, DynamoDB KMS encryption | Synapse TDE, SQL DB TDE, Cosmos DB CMK | BigQuery CMEK, Cloud SQL CMEK |
| Databricks | Customer-managed keys for managed services and workspace storage (premium/enterprise tiers) ⚠️ VERIFY tier names | same | same |

**Why customer-managed keys (CMK)?** Key policies give you a second, independent control (revoke the key and data becomes unreadable even to the provider's services), separate audit of every decrypt in CloudTrail / Key Vault logs, and control over rotation. Costs: KMS request charges, availability dependency on the key, and the risk of locking yourself out if the key is deleted (use deletion waiting periods and soft-delete/purge protection).

Terraform from Ch 19 already sets this on the lake bucket:
```hcl
resource "aws_s3_bucket_server_side_encryption_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.lake.arn     # a CMK; omit for the AWS-managed aws/s3 key
    }
    bucket_key_enabled = true
  }
}
```
Parquet also supports **modular encryption** (column-level keys inside the file, supported by Spark 3.2+ and pyarrow) for fine-grained protection that travels with the file ⚠️ NOT RUN.

## 3. In transit: TLS everywhere
| Hop | What to set |
|---|---|
| Clients ↔ object storage | HTTPS endpoints only; S3 bucket policy `Deny` when `aws:SecureTransport = false` (Ch 18 lab 03); Azure storage "secure transfer required" and minimum TLS 1.2 |
| JDBC to databases | `sslmode=verify-full` (Postgres), `encrypt=true;trustServerCertificate=false` (SQL Server); verify the certificate, don't just encrypt |
| Kafka | `security.protocol=SASL_SSL` (or `SSL` for mTLS), `ssl.endpoint.identification.algorithm=https`; brokers listen only on TLS listeners; inter-broker TLS too (Ch 13) |
| Spark internal | `spark.network.crypto.enabled=true` (RPC encryption), `spark.io.encryption.enabled=true` (shuffle spill files), `spark.ssl.*` for UIs; managed platforms (Databricks, EMR security configurations, Dataproc) offer switches for these |
| Private networking | Private endpoints / PrivateLink keep traffic off the public internet (Ch 18 lesson 10); still use TLS inside |
"Encrypted but certificate not verified" (`trustServerCertificate=true`, `verify=False`) protects against passive eavesdropping only, not against a man in the middle. Corporate proxies that intercept TLS need their CA installed, not verification turned off (Ch 19 lesson 01 passes such a CA as a build secret).

## 4. Key management
- **Hierarchy:** root keys in HSM-backed KMS → KEKs per dataset/domain → DEKs per file/object (lesson 06's envelope encryption).
- **Separation of duties:** key admins can manage keys but not read data; data engineers can read data through roles whose decrypt permission is granted in the key policy. Neither alone can do both.
- **Rotation:** automatic annual rotation of KMS keys (old versions kept for decrypting old data); rotate secrets (database passwords, peppers) on a schedule and after any exposure.
- **Per-environment and per-domain keys:** a dev role must not be able to decrypt prod data; a marketing domain can't decrypt HR data.
- **Secrets are not keys:** passwords, API tokens and connection strings live in Secrets Manager / Key Vault, fetched at runtime with workload identity; never in code, notebooks or job parameters.

## 5. What auditors ask, and the answers
| Question | Answer |
|---|---|
| Is data encrypted at rest? | Yes: SSE-KMS with customer-managed keys on lake buckets, TDE on databases, CMK on the workspace |
| In transit? | TLS 1.2+ everywhere, enforced by bucket policies and minimum-TLS settings; certificates verified |
| Who can decrypt? | Only the listed roles in each key policy; decrypts logged in CloudTrail / Key Vault diagnostics |
| How are keys rotated? | Automatic annual rotation; secrets rotated every 90 days |
| What about PII specifically? | Classified, field-protected (hash/tokenise/encrypt), masked by policy for most users (lesson 06) |

## 6. Interview answer
> "At rest, every cloud encrypts storage by default; for sensitive data I use customer-managed KMS or Key Vault keys so access to the key is a second control with its own audit trail, with bucket keys to keep KMS costs down. In transit, TLS 1.2+ on every hop with certificate verification: bucket policies deny non-TLS requests, JDBC uses verify-full, Kafka uses SASL_SSL, and Spark RPC and shuffle encryption are on where the platform doesn't do it. I'm clear that encryption at rest doesn't stop someone with valid credentials, so least privilege, field-level protection for PII and audit are what really reduce risk."

---

**Next:** [09: Pipeline Monitoring, Logging and Alerting](09-pipeline-monitoring-logging-alerting.md)
