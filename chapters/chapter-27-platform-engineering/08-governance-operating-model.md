# 08 · Governance Operating Model: Owners, Stewards, Review Boards ⭐⭐

> Lab: [lab_08_governance_model.py](project/labs/lab_08_governance_model.py) · output: [results](project/results/labs/lab_08_governance_model.txt)

Tools (catalogs, policies) don't govern anything on their own. An **operating model** says who decides what, how fast, and what is checked by machines instead of people.

## 1. Roles

| Role | Owns | Typically |
|---|---|---|
| **Data owner** | Accountable for a dataset or domain: who may use it, quality targets | A business leader (head of payments) |
| **Data steward** | Day-to-day: definitions, classification, access approvals, quality issues | A senior analyst or engineer in the domain |
| **Domain data team** | Builds and runs the data products | Engineers in the domain |
| **Platform team** | Golden paths, infra, policies as code, catalog | Central engineering |
| **Security / privacy** | Policies, audits, incident response | Central |
| **Governance board** | Standards, high-risk decisions, exceptions | Cross-functional, meets regularly |

## 2. Central board vs risk-based routing

The lab sends the same 420 change requests (60 days) through two models. The board meets weekly and can review 15 items:

```
model       auto  steward  board  p50 days  p90 days
central        0        0    420        70       122
federated    151      212     57         1         2
```

In the central model the board needs about 28 weeks to clear 60 days of requests. In the federated model, low-risk changes that pass the policy checks are auto-approved, medium ones go to the domain steward, and only high-risk ones (new PII, partner sharing, breaking changes) reach the board. Lead time drops from months to days, and the board spends **more** time on each risky change. Control goes up.

The risk score must be **explainable** (kind of change + classification + critical consumers + checks passed) so teams can predict where a change will go. Add **hard stops**: restricted data and PII never auto-approve, whatever the score. The lab asserts that nothing risky was auto-approved.

## 3. RACI

For each decision: exactly one **A**ccountable, at least one **R**esponsible, then **C**onsulted and **I**nformed. The lab's validator finds two classic mistakes:

```
golden-path module upgrades: no one responsible (someone must do the work)
break-glass access to prod: 2 accountable (exactly one is needed)
```

Two accountable people means nobody is.

## 4. Exceptions expire

```
W-01 KMS encryption   marketing.exports  EXPIRED 17 days ago -> enforce the rule
W-02 freshness SLO    riders.shifts      expires in 30 days -> remind owner
W-03 PII masking      support.tickets    no owner
W-04 required tags    legacy.hive_dump   never expires
```

A waiver without an owner and an expiry date is not an exception; it's an unwritten new policy.

## 5. Federated computational governance

This is the data mesh term (Ch 25 lesson 03) for what you just built: **global** standards (classification levels, required metadata, security policies) set centrally and enforced by code in the platform; **local** decisions (schemas, SQL, quality thresholds) made by domains. The board writes standards and handles exceptions; it doesn't approve every column.

## Interview angle
"How do you set up data governance without slowing everyone down?" Owners and stewards per domain, a clear RACI, standards enforced as code in the golden path, risk-based routing so only high-risk changes reach a board, hard stops for sensitive data, and an exception register with owners and expiry dates.

---

**Next:** [09 · The AI Data Platform: RAG at Scale, Index Refresh, Evaluation, Guardrails, Cost](09-ai-data-platform.md)
