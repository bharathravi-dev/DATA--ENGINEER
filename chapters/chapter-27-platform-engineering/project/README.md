# Chapter 27 project: a small internal data platform

Everything runs locally with Python. It uses DuckDB, pandas, numpy, pyarrow, delta-rs and PyYAML. There is no cloud account, Docker or Spark. Lab 03 also uses `terraform` and `opa` when they are installed, and falls back to the committed `plan.json` and a Python copy of the policies when they are not. Tested on 2026-12-15 with Python 3.13, Terraform 1.17.3, OPA 1.23.2 and the versions in `requirements.txt`.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./run_labs.sh      # 9 labs -> results/labs/*.txt (about a minute)
./run_local.sh     # 20 tests, the platform blueprint, checked solutions -> results/
```

Optional, for the real policy gate in lab 03: `brew install opa` and [install Terraform](https://developer.hashicorp.com/terraform/install). With them, `terraform plan` runs with fake credentials and skip flags, so it makes no cloud calls (it only plans creates).

## Layout

| Path | What |
|---|---|
| `common.py` | FoodRun event and restaurant generators (same as Ch 25 and 26) |
| `platform_kit/engine.py` | Config-driven ingestion (CSV, JSONL, SQLite with a watermark) -> Bronze Delta -> team SQL -> Silver Delta -> data checks |
| `platform_kit/cli.py` | The golden-path CLI: `new` scaffolds a data product, `run` runs it, `ready` is the 11-item production-readiness review |
| `infra/modules/data_product/` | The golden-path Terraform module: bucket, KMS key, versioning, encryption, public access block, tags |
| `infra/products/` | Three products using the module; `plan.json` is the exported plan (13 resources) |
| `policies/terraform.rego` | Policy as code (OPA, Rego v1); `terraform_test.rego` holds its unit tests |
| `policies/policies.py` | The same rules in Python, for machines without `opa` (tests check they agree) |
| `pipeline_under_test.py` + `tests/pyramid/` | A pipeline with switchable bugs and its unit, integration and data tests (lab 04) |
| `labs/lab_01 … lab_09` | Golden path, environments, IaC + policy, testing pyramid, catalog/lineage, multi-cloud, strangler migration, governance model, AI data platform |
| `mini_project.py` | Onboards three teams and writes `results/platform_report.md`; `--strict` exits 1 if any product isn't ready |
| `tests/test_platform.py` | 9 checks on the kit and the policy gate (2 need `opa`, and skip without it) |
| `solutions/solutions.py` | Checked solutions for exercises 2, 5, 7, 9, 11, 13, 14, 16, 18 |

## Not run here
- **Real cloud resources:** nothing is applied. `terraform plan` only. Workspaces, accounts, Unity Catalog or Purview are modelled in Python. ⚠️ VERIFY module arguments against the current AWS provider docs before you apply anything.
- **Real CI:** the generated `.github/workflows/ci.yml` is a template. It hasn't run on GitHub. NOT RUN.
- **Real embeddings and LLMs:** lab 09 uses hashing embeddings and placeholder prices. ⚠️ VERIFY prices with your provider.
