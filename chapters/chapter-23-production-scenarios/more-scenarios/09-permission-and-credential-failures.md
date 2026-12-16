# More Scenarios 09: Permission and Credential Failures

> "All S3 loads failed at 00:00 with AccessDenied" or "the Snowflake service user can't log in." Access failures usually come from a change someone else made: expiry, rotation, policy or ownership.

---

## 1. Usual causes
| Cause | Clue |
|---|---|
| Secret or client secret expired (service principal, OAuth app, PAT) | Started at a round time; "token expired"/"invalid_client" |
| Secret rotated in the vault but the job caches the old one | Some jobs work, long-running ones fail |
| IAM/RBAC policy changed (least-privilege cleanup, new SCP) | AccessDenied on a specific action/resource |
| Role ownership change, grants dropped by a `CREATE OR REPLACE` | Table exists but "insufficient privileges" after a deploy |
| Network rule (private endpoint, IP allowlist) | Timeouts rather than 403 |
| MFA/SSO enforced for a user that jobs used | Interactive users used as service accounts |

## 2. The answer
- **Clarify:** which jobs, which resources, since when; any security change announced?
- **Contain:** pause dependent jobs; don't "fix" by granting admin.
- **Diagnose:** the exact error and principal; cloud audit logs (CloudTrail, Azure Activity Log, GCP Audit Logs, warehouse login history) show the denied action and why.
- **Fix:** renew/rotate properly; restore the minimum missing grant through infrastructure code; restart jobs that cached secrets.
- **Prevent:** workload identity (no long-lived secrets) where possible; secret expiry alerts 30/7/1 days ahead; grants managed as code (Terraform, `GRANT` scripts, `COPY GRANTS`); service accounts, never personal users, for jobs; security changes announced to data on-call.

## 3. Check yourself
1. Why are round-time failures a clue?
2. Why is "just give it admin" the wrong fix?
3. What removes expiring secrets entirely?
