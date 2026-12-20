# 12 · Solutions

> Checked solutions (✅) are code in [solutions/solutions.py](project/solutions/solutions.py): run `python solutions/solutions.py` from `project/`. Output from 2026-12-15: [results/solutions.txt](project/results/solutions.txt).

**1.** Without the path, a team needs: a connector or ingestion job with a watermark (2–5 days), Bronze/Silver writing with idempotency (2), data checks (1), tests and fixtures (2), a CI workflow (1), Terraform for storage, keys and grants (2–3), monitoring and alerts (1–2), a runbook and catalog entry (1), and a security review (days to weeks of waiting). That's roughly 3–4 weeks. With the path it's an afternoon: the 11 lines of config and SQL, plus a description.

**2. ✅** Keep `policies.deny` and add one check for create actions on `aws_s3_bucket`: if the tag exists and isn't in the allowed set, add a message. On the test plan exactly one extra violation appears. In Rego, the same is `not t in allowed` inside a `deny contains msg if { ... }` rule.

**3.** Add `items.append(("freshness <= 24h for confidential", desc["classification"] != "confidential" or desc["slo"]["freshness_minutes"] <= 1440))`. The scaffold already sets 60 minutes, so it passes by default. That's the principle: new rules ship with defaults that satisfy them.

**4.** One sensible answer is 5 domains × 3 environments = 15 workload accounts, plus shared accounts for the platform (CI runners, artifact registry), security/logging (central audit logs, read-only for most people), and networking. Use one catalog metastore with `dev`, `test` and `prod` catalogs bound to their workspaces, and one schema per domain. Smaller companies start with 3 workload accounts and split by domain later. The cost of splitting late is migration work; the cost of splitting early is overhead.

**5. ✅** Recurse when both sides are dicts, and replace otherwise. Deep-copy the base first so callers' defaults aren't mutated. That bug is common and nasty: the second environment rendered inherits the first one's overrides.

**6.** Flatten both configs to dotted keys, compute the keys whose values differ, and fail if any differing key doesn't start with an allowed prefix. `schedule` differing then fails, which is what lab 02 shows.

**7. ✅** Score = base risk of the kind + classification weight + min(critical consumers, 3) + 2 if checks fail. A hard stop when the classification is restricted or the base risk is 4 or more (PII, partner share, breaking change). Auto only if score ≤ 3, checks pass and there is no hard stop; steward if score ≤ 6; otherwise board.

**8.** (a) unit; (b) data; (c) integration; (d) data; (e) unit; (f) integration.

**9. ✅** For each row: `row.count("A") != 1` is a problem, and `"R" not in row` is a problem. Report both for the same decision when both apply.

**10.** (1) Make `owner` mandatory at publish time (the readiness review already does), so new tables can't be unowned. (2) Infer owners for old tables from lineage and job ownership (who runs the job that writes it?), and send them a one-click confirm. (3) Revoke write access, then read access after notice, for tables still unowned after 30 days (the scream test, lesson 05). Report the KPI weekly to domain leads.

**11. ✅** Hash each current document. Embed when the id is new or the hash differs, and delete the ids that are gone. Deletes are the part people forget.

**12.** Do a BFS from the changed table (as in lab 05), sum a criticality weight per downstream table (critical = 5, other Gold = 2, Silver = 1), and route above a threshold (for example 8) to the board, otherwise to the steward. Show the score in the change request so teams learn the rule.

**13. ✅** recall@k = share of questions whose correct document appears in the top k. Gate = `candidate >= current - 0.05`. The test case drops from 100% to 50% and is blocked.

**14. ✅** All on the large model: 3M × (1,500 × $3 + 300 × $15) / 1M = $27,000 a month. With 30% cache hits, 2.1M paid calls, 15% large and 85% small: about $3,558. That's 87% less. Routing is the biggest lever, caching the second.

**15.** Start by measuring what crosses the boundary: which FoodRun teams need which grocery data, how often and how fresh. Usually the decision is: connect now (federated identity, replicate the few curated tables FoodRun needs into the primary cloud, nightly); plan consolidation in 6–12 months if the grocery platform has no unique reason to stay; record it as an ADR with a review date. Don't query 40 TB across clouds interactively.

**16. ✅** The gate needs at least N days and every one of the last N within tolerance. After cutover, a regression flips the route back to legacy. No code is deployed, which is why legacy keeps running during the safety period.

**17.** Inventory all 300 tables with lineage and consumers; group them into vertical slices (source → Gold → dashboard). Wave 1 is one slice with real consumers, medium complexity and a tolerant owner. It teaches the most at low risk. Then go in waves of 20–40 tables. Exit criteria per wave: parallel run of N days within tolerance, consumers switched, legacy jobs disabled, lineage shows no legacy readers. Leave the hardest jobs (heavy UDFs, odd formats) for wave 3+, when the team has its tools.

**18. ✅** Remote: 200 GB × 30 × 30 days × $0.09 = $16,200 a month. Replica: (300 + 10 × 30) GB × $0.09 + 300 GB × $0.023 ≈ $61 a month. Replicate the hot subset; never query across clouds on a schedule.

**19.** An example:
- Mission: "Every FoodRun team can publish a trusted, secure data product in a day."
- Users: domain data teams and analysts.
- In scope: golden paths, ingestion engine, infra modules and policies, catalog, CI templates, LLM gateway.
- Out of scope: domain SQL and business logic, and dashboards.
- OKRs: (1) median time from `new` to production-ready under 2 days; (2) 90% of prod products on the golden path; (3) catalog owner coverage 100%, classification 95%.

**20.** Sketch:
1. Read `product.yaml` and set `status: deprecated` and `deprecated_on`.
2. Load the lineage JSON and BFS downstream.
3. If any downstream table has `critical: true`, exit 1 with the list.
4. Otherwise print the owners to notify and the date reads will be revoked (today + 30 days).

Add a test with a small lineage file.

---

**Next:** [13 · Interview Questions: Platform Engineering and Operating Model](13-interview-questions.md)
