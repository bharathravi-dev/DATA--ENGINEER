# 09 · Network, Encryption and Secrets ⭐⭐

> Lab: [lab_08_network_encryption_secrets.py](project/labs/lab_08_network_encryption_secrets.py) · output: [results](project/results/labs/lab_08_network_encryption_secrets.txt)

## 1. Network: no public paths to data

The target design:
- **Storage is never public.** Block public access at the account level, not bucket by bucket.
- **Private endpoints / private links:** compute reaches storage and SaaS services (Databricks, Snowflake) over the cloud's private network, not the internet.
- **VPC / VNet layout:** separate subnets for compute, no inbound internet, outbound through a controlled egress (firewall or NAT) with an allow-list, which is exactly how this course's sandbox works.
- **Bucket policies that only allow** the private endpoint (`aws:SourceVpce`) and deny non-TLS requests.

Lab 08 lints three AWS-style bucket policies:

```
foodrun-lake-prod    ok
foodrun-exports      - PUBLIC: Allow to Principal '*' (anyone on the internet)
                     - NO NETWORK LIMIT ...  - NO TLS: missing Deny when aws:SecureTransport is false
foodrun-ml-scratch   - BROAD: Allow s3:* ...
```

Run such checks in CI on Terraform plans (policy as code, Ch 27) and continuously on the live account. Ch 18 lesson 10 covers the cloud-specific networking pieces.

## 2. Encryption

- **In transit:** TLS everywhere, including inside the VPC (JDBC with `ssl=true`, Kafka with TLS listeners). Enforce it with policy (the deny above), don't just recommend it.
- **At rest:** every cloud encrypts storage by default with provider-managed keys. **Customer-managed keys (CMK)** in a KMS (AWS KMS, Azure Key Vault, GCP Cloud KMS) let you control rotation, see every key use in audit logs, and revoke access by disabling the key.

**Envelope encryption** is how CMKs work at scale. Lab 08 implements it with the `cryptography` library:
- A **data key (DEK)** encrypts the data.
- The **master key (KEK)**, which never leaves the KMS, encrypts (wraps) the DEK.
- Rotating the KEK re-wraps the small keys only: "re-wrapped 5 keys (160 B of key material); 385 B of data untouched". At lake scale that is kilobytes instead of petabytes.

**Crypto-shredding.** Use one DEK per customer (or per tenant). Deleting that DEK makes the customer's data unreadable everywhere: the lake, replicas and every old backup. This answers GDPR and DPDP erasure requests without rewriting history (Ch 20 lesson 07). It only works if the wrapped keys live in a key store with its own retention, not inside the data backups.

## 3. Secrets

```
line 2: AWS access key: AWS_ACCESS_KEY_ID = "AKIAIO***"
line 3: password in URL: jdbc = "jdbc:postgresql://orders-db:5432/app?user=etl&passwo***"
line 5: Databricks token: headers = {"Authorization": "Bearer dapi01***"}
```

- **No secrets in code, notebooks, config files or job parameters.** Load them at runtime from a secret manager: Azure Key Vault, AWS Secrets Manager, GCP Secret Manager, Databricks secret scopes.
- Better still, **no secrets at all.** Use managed identities and workload identity federation (for example, GitHub Actions OIDC to the cloud, Ch 19) so there is nothing to leak.
- **Scan before commit and in CI** with gitleaks, trufflehog or GitHub secret scanning. If a secret reaches Git, deleting the line isn't enough, because it stays in history: **rotate it first.**
- Scanners must not leak what they find. The lab prints findings redacted.

## 4. Audit logs of access

Lesson 08 used audit logs for access reviews. For security architecture, also log key usage (KMS logs), secret reads, network flow logs, and admin actions. Centralise them in a SIEM, in a separate account, with retention set by policy.

## Interview angle
"Secure this data platform." Cover private endpoints with no public storage, TLS enforced by policy, customer-managed keys with envelope encryption (rotation re-wraps keys, crypto-shredding for erasure), managed identities or a secret manager with no keys in code, secret scanning in CI, and centralised audit logs. Show you know that replication and backups copy plaintext unless keys are designed per subject.

---

**Next:** [10 · Data Classification Driving Access Rules](10-data-classification.md)
