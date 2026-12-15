# 11: Modules, Packages, Configuration & CLIs

## What you'll learn
- Modules and imports (and how Python finds them)
- `if __name__ == "__main__":`
- Packages, `__init__.py`, absolute vs relative imports
- A professional project layout for a data pipeline
- Configuration: environment variables, `.env` files, JSON/YAML config, config layering
- Secrets handling (what never goes in code)
- Command-line interfaces with `argparse`
- Useful standard library modules to know

---

## 1. Modules & imports

A **module** is just a `.py` file. Importing it gives you access to its functions, classes and variables.
```python
>>> import math                              # import a whole module
>>> math.sqrt(16)
4.0
>>> from statistics import mean, median      # import specific names
>>> mean([60800, 800, 12000]), median([60800, 800, 12000])
(24533.333333333332, 12000)
>>> import datetime as dt                    # alias
>>> dt.date(2026, 3, 1).isoformat()
'2026-03-01'
```
**Style:** put imports at the top, grouped as standard library, then third-party, then your own modules. **Avoid `from module import *`** (you can't tell where names come from).

### How Python finds modules
It searches `sys.path` in order: the script's folder → `PYTHONPATH` → standard library → `site-packages` (your installed packages).
- `ModuleNotFoundError: No module named 'requests'` usually means the package isn't installed in the **active** venv.
- Naming your own file `json.py`, `csv.py`, `requests.py` or `pandas.py` **shadows** the real library, so imports break mysteriously. Don't do it.

### if __name__ == "__main__":
Every module has a `__name__`. It equals `"__main__"` when the file is **run directly**, and the module's name when it's **imported**.
```python
# cleaning.py
def clean_status(s: str) -> str:
    return s.strip().upper()

if __name__ == "__main__":          # runs only on `python cleaning.py`, NOT on `import cleaning`
    print(clean_status("  delivered "))
```
This lets one file be both a reusable module and a runnable script, and it stops imports from accidentally running a pipeline.

---

## 2. Packages: folders of modules

```
orders_pipeline/                 ← project root
├── pyproject.toml
├── README.md
├── config/
│   ├── base.json
│   └── prod.json
├── src/
│   └── orders_etl/              ← a PACKAGE (a folder of modules)
│       ├── __init__.py          ← marks it as a package (it can be empty)
│       ├── config.py
│       ├── extract.py
│       ├── transform.py
│       ├── load.py
│       └── pipeline.py          ← entry point: main()
└── tests/
    ├── test_transform.py
    └── test_pipeline.py
```
```python
# Absolute imports (preferred, clearer)
from orders_etl.transform import clean_row
from orders_etl import extract

# Relative imports (inside the package only)
from .transform import clean_row        # same package
from ..utils import helpers             # parent package
```
Run a module inside a package with `-m` from the project root: `python -m orders_etl.pipeline`. That sets up the import paths correctly; running `python src/orders_etl/pipeline.py` often breaks relative imports.

The [mini project](project/) follows this layout (simplified, without `src/`).

---

## 3. ⭐ Configuration

**Rule: code shouldn't change between environments (dev/test/prod). Configuration should.**
| Hard-coded (❌) | Configured (✅) |
|---|---|
| `path = "/Users/me/data/orders.csv"` | `path = config.input_path` |
| `db = "prod-db.company.com"` | `DB_HOST` env var |
| `password = "P@ss123"` | A secret manager or env var injected at runtime |

### Environment variables
```python
>>> import os
>>> os.environ["PIPELINE_ENV"] = "dev"            # (normally set outside Python)
>>> os.environ.get("PIPELINE_ENV", "local")
'dev'
>>> os.environ.get("NOT_SET", "default-value")
'default-value'
>>> int(os.environ.get("BATCH_SIZE", "1000"))     # env vars are always strings: convert them
1000
```
```bash
export PIPELINE_ENV=prod            # macOS/Linux shell
PIPELINE_ENV=prod python -m orders_etl.pipeline     # just for one command
```
`os.environ["X"]` raises a `KeyError` if X is missing. Use that for **required** settings, so the job fails fast with a clear error.

### .env files (local development)
```bash
# .env   ← add it to .gitignore! Never commit it.
PIPELINE_ENV=dev
DB_URL=postgresql://localhost:5432/practice
API_TOKEN=replace-me-locally
```
```python
from dotenv import load_dotenv      # pip install python-dotenv
load_dotenv()                       # reads .env into os.environ (existing env vars win)
token = os.environ["API_TOKEN"]
```
Commit a `.env.example` with placeholder values so teammates know which variables to set.

### Config files: JSON / YAML / TOML
```json
{ "input_path": "practice-data/orders.csv", "db_path": "output/orders.db",
  "reject_threshold": 0.25, "log_level": "INFO" }
```
```yaml
# config.yaml (pip install pyyaml) — supports comments, which makes it popular for pipelines
input_path: practice-data/orders.csv
db_path: output/orders.db
reject_threshold: 0.25
```
```python
import json, tomllib          # tomllib: standard library in 3.11+ (reads pyproject.toml-style files)
import yaml                   # third-party
cfg = json.load(open("config.json"))
cfg = yaml.safe_load(open("config.yaml"))        # ⚠️ always safe_load, never yaml.load (security)
cfg = tomllib.load(open("config.toml", "rb"))
```

### ⭐ Config layering (the standard pattern)
**defaults → environment file (dev/prod) → environment variables → CLI flags**, where each layer overrides the one before:
```python
>>> defaults = {"batch_size": 1000, "log_level": "INFO", "env": "dev"}
>>> prod_file = {"env": "prod", "batch_size": 5000}
>>> env_vars = {"log_level": "DEBUG"}                  # e.g. collected from os.environ
>>> cli_args = {"batch_size": 200}                     # e.g. from argparse (None values removed)
>>> {**defaults, **prod_file, **env_vars, **cli_args}
{'batch_size': 200, 'log_level': 'DEBUG', 'env': 'prod'}
```
Then load the result into a typed dataclass (file 09) so typos and missing keys fail at startup, not halfway through a run.

### Secrets: rules
1. **Never** put passwords, tokens or keys in code, notebooks, Git or logs.
2. Locally, use `.env` (gitignored). In the cloud, use a secret manager: **Databricks secret scopes** (`dbutils.secrets.get("scope", "key")`), AWS Secrets Manager, Azure Key Vault, GCP Secret Manager.
3. Prefer **identity-based access** (IAM roles, managed identities, service principals) over long-lived keys.
4. If a secret is ever committed, **rotate it**. Deleting the commit isn't enough.

---

## 4. Command-line interfaces with argparse

Pipelines are run by schedulers (Airflow, cron, Databricks Jobs) with **parameters**: the date to process, the environment, a dry-run flag.
```python
# pipeline.py
import argparse
from datetime import date

def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Load orders into the warehouse")
    p.add_argument("--config", required=True, help="Path to the JSON config file")
    p.add_argument("--run-date", type=date.fromisoformat, default=date.today(),
                   help="Business date to process (YYYY-MM-DD)")
    p.add_argument("--env", choices=["dev", "test", "prod"], default="dev")
    p.add_argument("--dry-run", action="store_true", help="Validate only, don't write")
    p.add_argument("--log-level", default="INFO")
    return p.parse_args(argv)

if __name__ == "__main__":
    args = parse_args()
    print(args.config, args.run_date, args.env, args.dry_run)
```
```bash
python pipeline.py --config config.json --run-date 2026-03-01 --env prod --dry-run
python pipeline.py --help          # auto-generated help text
```
```python
>>> import argparse
>>> from datetime import date
>>> p = argparse.ArgumentParser()
>>> _ = p.add_argument("--run-date", type=date.fromisoformat)
>>> _ = p.add_argument("--dry-run", action="store_true")
>>> args = p.parse_args(["--run-date", "2026-03-01", "--dry-run"])     # pass a list to test it without a shell
>>> args.run_date, args.dry_run
(datetime.date(2026, 3, 1), True)
```
Passing `argv` explicitly (as in `parse_args(argv=None)` above) makes the CLI **testable**. Third-party alternatives with nicer ergonomics: `click`, `typer`.

**Backfills:** a `--run-date` parameter is what makes reprocessing history possible (`for d in dates: run(d)`). An idempotent job (Chapter 1, MERGE / partition overwrite) plus a date parameter means safe reruns and backfills.

---

## 5. Standard library modules worth knowing

| Module | Use |
|---|---|
| `os`, `pathlib`, `shutil`, `glob`, `tempfile` | Files and folders |
| `csv`, `json`, `gzip`, `zipfile`, `tomllib`, `configparser` | Formats |
| `datetime`, `zoneinfo`, `time`, `calendar` | Time (file 12) |
| `logging` | Logs (file 08) |
| `argparse` | CLIs |
| `collections`, `itertools`, `functools`, `operator` | Data structures and functional tools |
| `re`, `string`, `textwrap` | Text |
| `subprocess` | Run shell commands (`subprocess.run(["ls", "-l"], check=True)`) |
| `concurrent.futures`, `threading`, `multiprocessing`, `asyncio` | Parallelism (file 17) |
| `sqlite3` | An embedded database (file 14) |
| `urllib`, `http` | Basic HTTP (prefer `requests`) |
| `hashlib`, `uuid`, `secrets` | Hashes (row fingerprints), unique ids, secure tokens |
| `dataclasses`, `typing`, `enum`, `abc` | Modelling |
| `unittest`, `doctest` | Testing (pytest is preferred; file 16) |
| `statistics`, `decimal`, `math`, `random` | Numbers |

```python
>>> import hashlib, uuid
>>> hashlib.md5("1|Anil|Bangalore".encode()).hexdigest()[:12]     # a row hash for change detection / surrogate keys
'e30019559b0e'
>>> len(str(uuid.uuid4()))                                        # a unique run id
36
```

---

## In PySpark / Databricks
- Notebooks can import your own modules: put `.py` files in a Git folder (Repos) or a workspace folder and `import transform`; or build a **wheel** (`.whl`) and install it on the cluster. Mature teams keep the logic in packages and keep notebooks thin.
- **Job parameters / widgets:** `dbutils.widgets.get("run_date")` is the notebook equivalent of argparse; Python script tasks receive `sys.argv` parameters.
- Secrets: `dbutils.secrets.get(scope="kv", key="db-password")`. The value is redacted in notebook output.
- Databricks Asset Bundles (Chapter 6) define jobs and their parameters per environment in YAML: config layering in practice.

## Common mistakes
1. Naming files after libraries (`json.py`, `pandas.py`)
2. Circular imports (A imports B, which imports A). Restructure, or move the shared code into a third module.
3. Running package modules as scripts instead of with `python -m`
4. Hard-coded paths and credentials
5. Committing `.env` or keys
6. `yaml.load` instead of `yaml.safe_load`
7. Forgetting that env vars are strings (`"False"` is truthy!)

## Interview questions
1. Module vs package? What is `__init__.py` for?
2. What does `if __name__ == "__main__"` do?
3. How do you manage configuration across dev/test/prod?
4. How do you handle secrets in a pipeline?
5. Absolute vs relative imports?
6. How would you make a job rerunnable for a past date?
7. What causes a circular import?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#11-modules-packages-config-cli))
1. Create a package `myetl/` with `cleaning.py` (containing `clean_status`) and `main.py` that imports it. Run it with `python -m myetl.main`.
2. Write `load_config(path)` that merges defaults, a JSON file and env vars starting with `ETL_` (e.g. `ETL_BATCH_SIZE=500` → `batch_size: 500`, converted to int when it's numeric).
3. Write an argparse CLI with `--start-date` and `--end-date`, and print every date in between (inclusive): a backfill loop.
4. Write `env_bool(name, default=False)` that correctly interprets "true/1/yes" and "false/0/no".

**Next:** [12-datetime-and-timezones.md](12-datetime-and-timezones.md)
