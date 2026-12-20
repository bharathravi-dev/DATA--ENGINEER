# 12: The Dev → Prod Deployment Process

> "How do you get a change into production?" This question checks whether you've worked on a team: version control, reviews, tests, environments, automated deploys, safe data changes and rollback. The hands-on version is Chapter 19.

**Labs:** Chapter 19's CI runner, Databricks Asset Bundles and Terraform labs ([../chapter-19-devops-for-data/README.md](../chapter-19-devops-for-data/README.md))

---

## 1. The flow
```
feature branch -> pull request (review + CI: lint, unit tests, data tests on samples, bundle/terraform validate)
   -> merge to main -> CD deploys to dev/test automatically -> integration tests on test data
   -> approval gate -> deploy to prod (same artifact, prod config) -> smoke checks -> monitor
```
| Piece | What it guarantees |
|---|---|
| Git + PR review | every change is visible and reviewed |
| CI tests (Ch 2, Ch 9, Ch 19) | logic is right on small data; code style; no secrets |
| Environments (dev/test/prod) with separate data, credentials, workspaces | changes are proven before touching prod data |
| Infrastructure as code (Terraform, bundles) | environments are identical except config |
| One artifact promoted through environments | prod runs exactly what was tested |
| Approval gate | a human signs off on prod changes |
| Smoke checks + monitors | a bad deploy is caught in minutes |

## 2. The data-specific parts (where answers usually go thin)
- **Schema changes:** additive first (new nullable column), backfill, switch readers, then remove the old column later (expand/contract). Never rename in place on a shared table (lesson 03).
- **Logic changes that alter history:** deploy to a new table/version (`orders_v2`), backfill (lesson 05), reconcile against the old, switch consumers via a view, keep the old for rollback.
- **Testing with data:** unit tests on tiny DataFrames; data tests (uniqueness, not-null, reconciliation) on a recent prod-like sample in test; compare old vs new outputs on the same input (diff test).
- **Rollback:** code rollback = redeploy the previous artifact; data rollback = Delta `RESTORE`/time travel or the view switch back. Practise it.
- **Secrets and permissions:** secrets in a vault, service principals per environment, no personal credentials in jobs (Ch 18).

## 3. The answer in 60 seconds
"Branch and PR with review; CI runs lint, unit tests and data tests on samples; merge triggers CD to dev and test using bundles and Terraform; integration tests run on test data; a manual approval promotes the same artifact to prod; smoke checks and monitors confirm. For changes that affect data, we expand/contract schemas, build new versions side by side, reconcile, then switch a view, so rollback is a pointer change."

## Check yourself
1. Why promote one artifact rather than rebuilding per environment?
2. Describe expand/contract for renaming a column.
3. How do you roll back a logic change that already rewrote a table?

---

**Next:** [13: Mini Project: "The Dashboard Numbers Are Wrong"](13-mini-project-wrong-dashboard-numbers.md)
