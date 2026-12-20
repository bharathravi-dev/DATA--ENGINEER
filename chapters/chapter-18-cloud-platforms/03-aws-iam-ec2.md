# 03: AWS IAM and EC2 Basics

> Most cloud security incidents in data teams are IAM mistakes: keys in notebooks, `s3:*` on `*`, public buckets. Learn how AWS evaluates policies, how roles give workloads temporary credentials, and the EC2 basics every Spark cluster sits on.

## What you'll learn
- Principals, policies, roles; identity vs resource policies
- The evaluation rule: explicit Deny > Allow > implicit Deny
- A least-privilege policy for a pipeline
- EC2: instance types, purchasing options, instance profiles

**Lab:** [project/labs/lab_03_iam_least_privilege.py](project/labs/lab_03_iam_least_privilege.py) (evaluator: [project/iam_eval.py](project/iam_eval.py)) · output [results/labs/lab_03_iam_least_privilege.txt](project/results/labs/lab_03_iam_least_privilege.txt)

---

## 1. Vocabulary
| Term | Meaning |
|---|---|
| Principal | who acts: IAM user, role session, AWS service, federated user |
| Identity policy | attached to a user/group/role: what *it* may do |
| Resource policy | attached to a resource (bucket policy, KMS key policy, Glue catalog policy): *who* may use it |
| Role | an identity without long-lived keys; **assumed** by a service or user via STS, giving temporary credentials |
| Trust policy | on a role: who is allowed to assume it |
| SCP | Organizations-level guardrail: the maximum any account may do |
| Permission boundary | maximum permissions an identity policy can grant (for delegated admin) |

A statement: `Effect` (Allow/Deny), `Action` (`s3:GetObject`, wildcards allowed), `Resource` (ARN, wildcards allowed), optional `Condition` (`aws:SecureTransport`, `aws:SourceVpce`, `s3:prefix`, `aws:PrincipalOrgID` ...).

## 2. How AWS decides
1. Any applicable **explicit Deny** → denied.
2. Otherwise any **Allow** (identity or resource policy, same account) → allowed (if SCPs and boundaries also allow).
3. Otherwise → **implicit deny**.

Lab 03 evaluates the ingestion job's policy plus a bucket policy:
```
put a raw order file           s3:PutObject       -> Allow        (ReadWriteRawOrders)
read curated (not its job)     s3:GetObject       -> ImplicitDeny
list the whole bucket          s3:ListBucket      -> ImplicitDeny
delete a raw file              s3:DeleteObject    -> ExplicitDeny (NoDeletesEver)
put over plain HTTP            s3:PutObject       -> ExplicitDeny (DenyInsecureTransport)
ADMIN reads over plain HTTP    s3:GetObject       -> ExplicitDeny (DenyInsecureTransport)
```
The last line is the point of guardrails: an explicit Deny in a bucket policy stops even an admin. Cross-account access needs an Allow on **both** sides (the caller's identity policy and the resource policy).

## 3. A least-privilege pipeline policy
```json
{"Version": "2012-10-17", "Statement": [
  {"Sid": "ListOnlyRawPrefix", "Effect": "Allow", "Action": "s3:ListBucket", "Resource": "arn:aws:s3:::foodrun-lake-prod",
   "Condition": {"StringLike": {"s3:prefix": ["raw/orders/*"]}}},
  {"Sid": "ReadWriteRawOrders", "Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject"],
   "Resource": "arn:aws:s3:::foodrun-lake-prod/raw/orders/*"},
  {"Sid": "UseLakeKey", "Effect": "Allow", "Action": ["kms:GenerateDataKey", "kms:Decrypt"], "Resource": "arn:aws:kms:...:key/lake-key"},
  {"Sid": "NoDeletesEver", "Effect": "Deny", "Action": ["s3:DeleteObject", "s3:DeleteObjectVersion"], "Resource": "arn:aws:s3:::foodrun-lake-prod/*"}]}
```
- `ListBucket` applies to the **bucket** ARN; `GetObject`/`PutObject` to **object** ARNs (`bucket/*`). Mixing them up is the most common S3 policy bug.
- SSE-KMS buckets also need KMS permissions, or reads fail with AccessDenied that looks like an S3 problem.
- One role per job/workload, named after it (`foodrun-ingest-job`), so CloudTrail shows who did what.

## 4. Roles everywhere, keys nowhere
| Workload | How it gets credentials |
|---|---|
| EC2 / EMR nodes | instance profile (a role attached to the instance) |
| Glue job, Lambda, ECS task | execution / task role |
| Pods on EKS | IRSA or EKS Pod Identity |
| Databricks on AWS | instance profiles or Unity Catalog storage credentials (an IAM role) |
| GitHub Actions | OIDC federation → `sts:AssumeRoleWithWebIdentity` (no stored keys; Chapter 19) |
| Humans | IAM Identity Center (SSO) with permission sets |
Lab: the role `foodrun-ingest-job` is assumable only by `glue.amazonaws.com`; `sts:AssumeRole` returns temporary credentials (`ASIA...`) that expire.

## 5. EC2 basics for data engineers
- **Instance families**: general purpose `m` (balanced), compute `c`, memory `r`/`x` (Spark with big shuffles and caching), storage `i`/`d` (local NVMe for shuffle), GPU `p`/`g`. Graviton (`*g`, ARM) is usually cheaper per performance.
- **Purchasing**: On-Demand, **Spot** (up to ~90% cheaper, 2-minute interruption notice), Savings Plans / Reserved Instances for steady baselines. Spark workers on Spot, driver/master on On-Demand (lab 11).
- **Storage**: EBS volumes (network disks, gp3), instance store (local NVMe, lost on stop). Shuffle-heavy Spark likes instance store.
- **Networking**: instances live in subnets of a VPC; security groups are stateful firewalls (lesson 10).
- Placement: keep clusters in the same region (and often the same AZ) as the data to avoid transfer cost and latency.

## 6. Interview answer
> "IAM evaluation is explicit deny first, then any allow, else implicit deny. Workloads use roles with temporary credentials (instance profiles, execution roles, IRSA, OIDC for CI), never access keys. I scope policies by action and resource, remember ListBucket is on the bucket ARN and Get/Put on object ARNs, add KMS permissions for encrypted buckets, and use explicit denies and SCPs as guardrails, like denying non-TLS access in the bucket policy."

---

**Next:** [04: AWS Processing: Glue, EMR, Athena, Redshift](04-aws-emr-glue-athena-redshift.md)
