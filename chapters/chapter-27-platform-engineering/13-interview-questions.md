# 13 · Interview Questions: Platform Engineering and Operating Model

At this level interviewers want to hear how you make many teams fast **and** safe at once. Answer with the mechanism (what runs, where, who decides), not with tool names alone.

## Platform and golden paths
1. **What is an internal data platform?** A product for internal teams: golden paths, self-serve ingestion, shared infra modules, CI templates, catalog and policies, with a roadmap, docs, support and adoption metrics.
2. **What is a golden path?** A supported, pre-wired default way to do a common job (ingest a table, publish a Gold table). Teams can leave it, but then they own what it would have given them.
3. **How do you know a platform is working?** Time to first data product, share of products on the golden path, incidents and cost per product, user satisfaction surveys. Not the number of features shipped.
4. **Templates or a library?** Copied templates drift and fixes don't reach anyone. Prefer a versioned engine or library plus a thin scaffold, so upgrades reach every team.
5. **When is it too early for a platform team?** Before there are three teams doing the same thing. Extract the path from working pipelines.
6. **What should the readiness review check automatically?** Owner and contact, description, classification, PII masking, SLO, runbook, CI, standard infra module, tests passing, data checks on a real run, version. People review what code can't judge.
7. **How do you handle teams that refuse the golden path?** Find out why: a missing feature is roadmap input. Allow the escape hatch with clear ownership. Keep the security policies mandatory either way.

## Environments and IaC
8. **How do you separate dev, test and prod?** Separate accounts or subscriptions, workspaces and catalogs; CI-only deploys to prod; synthetic data in dev, masked samples in test.
9. **How do you avoid "works in test, fails in prod"?** One artifact promoted unchanged, one config with per-environment overrides, promotion checks that only allowed keys differ, the same schedule tested first.
10. **Why shared Terraform modules?** Every team gets the same safe shape (tags, encryption, no public access) from a few lines, and the platform can upgrade them centrally with versions.
11. **What is policy as code?** Rules written as code (OPA/Rego, Sentinel, Checkov) that evaluate the plan JSON in CI and block apply, with unit tests for the rules.
12. **Why policies in CI *and* in the cloud control plane?** CI gives fast feedback; control-plane guardrails (SCPs, Azure Policy) catch anything created another way.
13. **How do you handle exceptions to a policy?** An allow-list in code, reviewed, each entry with an owner and an expiry date. Expired waivers get enforced.

## Testing
14. **Describe the testing pyramid for pipelines.** Many unit tests for logic, a few integration tests on fixtures for wiring, data tests on real outputs every run, including in prod.
15. **What can't code tests catch?** Changes in the input data: duplicates, nulls, late data, schema drift. That's what data tests are for.
16. **Which tests block a release and which only warn?** Correctness (keys, nulls, reconciliation of money) block; volume anomalies usually warn first, with an owner to investigate.

## Catalog, lineage, governance
17. **How would you choose a catalog?** One that enforces access where the data lives (Unity, Lake Formation/Glue, Purview, Dataplex), lineage from run events, possibly a discovery catalog on top for many tools.
18. **Why automatic lineage?** It's always current and covers every job. Hand-drawn lineage is stale within weeks.
19. **What is blast radius analysis?** A walk through lineage downstream of a change to find affected tables, critical consumers and owners to notify or ask for approval.
20. **How do you safely delete a dataset?** Mark deprecated, notify owners and downstream from lineage, revoke reads for a period (scream test), archive, delete. Job reads count, not only human reads.
21. **Data owner vs data steward?** Owner: accountable (who may use it, quality targets), usually a business leader. Steward: day-to-day definitions, classification, access approvals.
22. **How do you stop a governance board becoming a bottleneck?** Risk-based routing: auto-approve low risk when policy checks pass, stewards handle medium, the board only high risk. Add hard stops for PII and restricted data.
23. **What makes a good RACI?** Exactly one Accountable, at least one Responsible per decision. Two Accountables means none.
24. **What is federated computational governance?** Global standards defined centrally and enforced as code in the platform; local decisions made by domains.

## Multi-cloud and migrations
25. **When is multi-cloud worth it?** Regulation or contracts, acquisitions, one uniquely better service for a scoped workload, on-prem data that must stay. Not generic lock-in fear.
26. **What is data gravity?** Large data is expensive and slow to move (egress, time), so compute moves to the data. Replicate small hot subsets instead of querying across clouds.
27. **What's your exit plan from a cloud without going multi-cloud?** Open table formats, IaC for everything, standard SQL and orchestration, contracts on data products, and a documented ADR.
28. **Strangler pattern for data?** A routing layer (views, aliases or a semantic layer) in front of consumers; move datasets one by one; retire legacy as it empties.
29. **What is a parallel run and how long?** Both pipelines produce output from the same input; reconcile daily; long enough to cover the business cycles that matter (month end for finance), with a gate of N clean days.
30. **What do you reconcile?** Row counts, aggregates by key dimensions, sampled row-level diffs, with tolerances agreed per dataset with the owner.
31. **How do you roll back a cutover?** Flip the route back to legacy, which keeps running read-only for a safety period. No redeploy.
32. **Biggest migration mistakes?** Big bang, migrating tables but not consumers, changing logic during translation, no agreed tolerances, decommissioning legacy too early.

## AI data platform
33. **How do you keep a vector index fresh cheaply?** Content hashes per chunk; re-embed only new or changed chunks, delete removed ones; full re-embed only when the embedding model changes.
34. **How do you stop RAG quality regressing?** A golden question set per use case; retrieval metrics (recall@k) and graded answers as a CI gate for any change to chunking, embedder or prompts.
35. **What guardrails does a shared AI platform provide?** PII redaction before external calls, permission-aware retrieval, screening retrieved text for injected instructions, output checks, limits on what tools the model may call, logging.
36. **How do you control LLM costs?** Route easy tasks to small models, cache, trim context, batch offline work, meter and cap per-team budgets through a gateway.

---

**Next:** [14 · Practice Plan and Checklist](14-practice-plan-and-checklist.md)
