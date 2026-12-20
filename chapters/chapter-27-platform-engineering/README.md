# Chapter 27: Platform Engineering & Operating Model

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-27-platform-engineering--operating-model) (Part G: Architect).
> Previous: [Chapter 26: Non-functional Requirements](../chapter-26-non-functional-requirements/README.md) · Next: [Chapter 28: Architect Skills Beyond Technology](../chapter-28-architect-skills/README.md)
>
> **Before you start:** Finish Ch 26 and Ch 25 (and Ch 19 for Terraform). Needs Python and delta-rs; Terraform and OPA are optional.

## Why this chapter matters
- **One team can hand-build pipelines; twenty can't.** At company scale the architect's job shifts from building pipelines to building the platform that lets every team build them quickly and safely.
- **Safety has to be the default, not a review meeting.** Golden paths, shared modules and policies as code put the security and quality standards into the tools, so a team gets them without asking.
- **Most architect projects are migrations and operating models.** Moving off Hadoop or a legacy warehouse, setting up governance, and adding AI on top of data are where senior roles spend their time.

## How this chapter is organised
Each lesson has a lab, and together they build a small but real platform in [project/](project/):
- [platform_kit](project/platform_kit/) is a golden-path CLI that scaffolds a data product (descriptor, SQL, tests, CI, Terraform, runbook), runs config-driven ingestion into Delta tables, and runs an 11-item production-readiness review.
- [infra/](project/infra/) holds a Terraform module, which is planned offline, and [policies/](project/policies/) holds OPA Rego policies that gate the plan.
- The other labs run a testing pyramid that catches three kinds of bugs, catalog KPIs and blast radius from lineage, egress numbers for multi-cloud, a strangler migration with a rollback, risk-based governance routing, and an AI platform with incremental index refresh, an evaluation gate, guardrails and LLM cost control.

The mini project onboards three FoodRun teams and writes a platform report. Outputs from 2026-12-15 are in [project/results/](project/results/).

| File | What you'll learn | Time |
|---|---|---|
| [01-golden-paths-self-serve.md](01-golden-paths-self-serve.md) ⭐⭐ | Platform as a product, golden paths, config-driven ingestion, automated readiness review | 1 hr |
| [02-environments-workspaces-accounts.md](02-environments-workspaces-accounts.md) ⭐⭐ | dev/test/prod, accounts and workspaces, layered config, promotion checks, non-prod data | 45 min |
| [03-iac-at-scale-policy-as-code.md](03-iac-at-scale-policy-as-code.md) ⭐⭐⭐ | Terraform modules, plan JSON, OPA/Rego policies and their tests | 1.5 hrs |
| [04-testing-pyramid-for-pipelines.md](04-testing-pyramid-for-pipelines.md) ⭐⭐ | Unit, integration and data tests as CI stages | 45 min |
| [05-catalog-lineage-strategy.md](05-catalog-lineage-strategy.md) ⭐⭐ | Choosing a catalog, automatic lineage, KPIs, blast radius, deprecation | 45 min |
| [06-multi-cloud-hybrid.md](06-multi-cloud-hybrid.md) ⭐⭐ | Data gravity, egress, the cost of two platforms, a decision rule | 30 min |
| [07-migrations-strangler-parallel-run.md](07-migrations-strangler-parallel-run.md) ⭐⭐⭐ | Strangler pattern, waves, parallel runs, cutover gates, rollback | 1 hr |
| [08-governance-operating-model.md](08-governance-operating-model.md) ⭐⭐ | Owners, stewards, boards, risk-based routing, RACI, exceptions | 45 min |
| [09-ai-data-platform.md](09-ai-data-platform.md) ⭐⭐⭐ | Index refresh, evaluation gates, guardrails, LLM cost control | 1 hr |
| [10-mini-project-foodrun-platform-blueprint.md](10-mini-project-foodrun-platform-blueprint.md) ⭐⭐⭐ | **Mini project:** onboard three teams and report readiness | 2–3 hrs |
| [11-exercises.md](11-exercises.md) | 20 exercises | |
| [12-solutions.md](12-solutions.md) | Solutions (9 checked by code) | |
| [13-interview-questions.md](13-interview-questions.md) | 36 questions with answers | |
| [14-practice-plan-and-checklist.md](14-practice-plan-and-checklist.md) | 3-week plan and roadmap checklist | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`. That installs DuckDB, pandas, numpy, delta-rs, PyYAML and pytest. You don't need a cloud account.
2. `./run_labs.sh` runs the 9 labs (about a minute).
3. `./run_local.sh` runs the 20 tests, the mini project and the checked solutions.
4. Optional: install `opa` (`brew install opa`) and Terraform to run the real policy gate in lab 03. Without them, the lab uses the committed plan and a Python copy of the policies.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 2 L16 and Ch 19: testing, CI/CD, Docker, Terraform basics | Ch 28: explaining a platform to stakeholders, writing the design doc and roadmap |
| Ch 20: data quality, catalog, lineage, PII | |
| Ch 21: RAG, vector stores, MLflow | |
| Ch 22 lab 07: migration reconciliation | |
| Ch 25: data mesh, data products, contracts, ADRs | |
| Ch 26: NFRs, security, FinOps guardrails | |

## Key references
| Resource | Why |
|---|---|
| [CNCF Platforms white paper](https://tag-app-delivery.cncf.io/whitepapers/platforms/) | What an internal platform is and how to measure it |
| *Team Topologies* (Skelton, Pais) | Platform teams, stream-aligned teams, cognitive load |
| [Open Policy Agent docs](https://www.openpolicyagent.org/docs/latest/) and [Terraform JSON output format](https://developer.hashicorp.com/terraform/internals/json-format) | Rego and the plan JSON used in lab 03 |
| [OpenLineage](https://openlineage.io/docs/) | Lineage events from jobs |
| [Martin Fowler: Strangler Fig Application](https://martinfowler.com/bliki/StranglerFigApplication.html) | The migration pattern |
| *Data Mesh* (Zhamak Dehghani), chapters on federated computational governance | Governance as code |
| [Unity Catalog](https://docs.databricks.com/aws/en/data-governance/unity-catalog/), [Microsoft Purview](https://learn.microsoft.com/purview/) docs | Catalog features (⚠️ VERIFY: they change often) |
