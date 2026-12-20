# 10: Cloud Concepts Common to All: Networking, IAM, Least Privilege

> Data platforms fail security reviews on networking and identity, not on Spark code. Learn the network building blocks, private connectivity to storage and databases, and least-privilege patterns that apply on every cloud.

## What you'll learn
- VPC / VNet, subnets, route tables, NAT, security groups / NSGs
- Private endpoints, service/gateway endpoints, private DNS
- Least privilege and separation of environments
- Encryption, audit logging, and a security review checklist

⚠️ NOT RUN: networking can't be emulated meaningfully on one laptop; examples are Terraform-style sketches (Chapter 19 runs Terraform).

---

## 1. Network building blocks
| Concept | AWS | Azure | GCP |
|---|---|---|---|
| Private network | VPC (regional) | VNet (regional) | VPC (global, regional subnets) |
| Subnet | per AZ | per VNet | per region |
| Stateful firewall on a resource | Security group | NSG (on subnet/NIC) | Firewall rules (on network, by tag/SA) |
| Outbound internet for private hosts | NAT gateway | NAT gateway | Cloud NAT |
| Private access to PaaS | Gateway endpoint (S3, DynamoDB), Interface endpoint (PrivateLink) | Private endpoint (Private Link), service endpoint | Private Service Connect, Private Google Access |
| Connect to on-prem | VPN, Direct Connect | VPN Gateway, ExpressRoute | Cloud VPN, Interconnect |
| Connect networks | VPC peering, Transit Gateway | VNet peering, Virtual WAN | VPC peering, Network Connectivity Center |

- Put compute (EMR, Databricks classic compute, Dataproc) in **private subnets** with no public IPs.
- Reach storage privately: an **S3 gateway endpoint** is free and keeps traffic off the NAT gateway (which charges per GB processed); on Azure a **private endpoint** gives the storage account a private IP in your VNet and needs a **private DNS zone** (`privatelink.blob.core.windows.net`, `privatelink.dfs.core.windows.net`) so the normal hostname resolves to it.
- Then lock the PaaS resource down: storage firewall "deny public network access", bucket policy `aws:SourceVpce`, Databricks **secure cluster connectivity** (no public IPs) with **VNet injection** and Private Link to the control plane.
- Most "it can't connect" problems are DNS (private zone not linked to the VNet) or a missing route/NAT for package downloads.

```hcl
# ⚠️ NOT RUN, sketch: S3 gateway endpoint + a bucket policy that only allows access through it
resource "aws_vpc_endpoint" "s3" {
  vpc_id            = aws_vpc.data.id
  service_name      = "com.amazonaws.ap-south-1.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = [aws_route_table.private.id]
}
# bucket policy statement: Deny s3:* unless "aws:SourceVpce" == aws_vpc_endpoint.s3.id (exempt break-glass admin role)
```

## 2. Least privilege, in practice
- **Separate accounts/subscriptions/projects per environment** (dev, test, prod) and per sensitivity; prod data never readable from dev by default.
- **Groups and roles, not individuals**: grant to `data-engineers-prod-readonly`, not to Bharath.
- **Workload identities** per pipeline (lessons 03, 08, 09); no shared "etl" super-identity.
- **Just-in-time elevation** for humans in prod (PIM on Azure, temporary permission sets on AWS); break-glass accounts with alerts.
- **Data-level permissions** in the catalog (Lake Formation, Unity Catalog, BigQuery column-level security, row access policies, dynamic masking) rather than per-bucket rules.
- Review: IAM Access Analyzer (AWS), Entra access reviews, GCP IAM Recommender remove unused permissions.

## 3. Encryption and audit
- At rest: on by default everywhere; use customer-managed keys (KMS / Key Vault / Cloud KMS) when compliance requires control and revocation.
- In transit: TLS everywhere; deny non-TLS in storage policies (lab 03).
- Audit: CloudTrail (incl. S3 data events), Azure Activity Log + diagnostic settings + storage logs to Log Analytics, GCP Cloud Audit Logs (Data Access logs for BigQuery/GCS). Ship to a central, tamper-resistant log account.
- PII: classify (Macie, Purview, Sensitive Data Protection), tokenize or mask in silver, keep raw PII in a restricted zone (Chapter 20).

## 4. Security review checklist for a data platform
1. No public buckets/containers; public network access disabled on storage, warehouses, databases.
2. Compute in private subnets; private endpoints + private DNS to PaaS; egress controlled.
3. No long-lived keys: roles, managed identities, service accounts, OIDC federation for CI.
4. Least-privilege per workload; catalog-level grants for people.
5. Encryption at rest with the right key ownership; TLS enforced.
6. Audit logs on, centralized, alerting on risky actions (policy changes, mass deletes, public exposure).
7. Separate environments; infrastructure as code with review (Chapter 19).
8. Backups/versioning/replication tested by a restore drill.

## 5. Interview answer
> "I keep compute in private subnets without public IPs and reach storage and databases over private endpoints with private DNS, then disable public network access on those services. Identity is per-workload roles or managed identities with least privilege, catalog-level grants for people, separate accounts or subscriptions per environment, and no long-lived keys. Encryption at rest with customer-managed keys where required, TLS enforced, and audit logs centralized with alerts."

---

**Next:** [11: Cost Optimization](11-cost-optimization.md)
