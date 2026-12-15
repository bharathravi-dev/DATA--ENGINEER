# 16: Testing & Code Quality ⭐

> Testing is the clearest difference between "script writers" and **data engineers who can be trusted with production**. Interviewers for mid and senior roles ask: "How do you test your pipelines?"

## What you'll learn
- Why test data pipelines, and what to test
- **pytest**: test functions, assertions, running tests, reading failures
- Fixtures (including `tmp_path`), `parametrize`, testing exceptions
- Mocking external systems (APIs, databases, time) with `unittest.mock`
- Testing PySpark code (preview)
- Code quality tools: **ruff** (lint + format), **mypy** (type checking), **pre-commit**
- Data tests vs code tests
- CI basics: running the tests on every push

---

## 1. Why test pipelines?

A pipeline bug doesn't crash loudly. It **silently produces wrong numbers**, and someone finds out a month later from a dashboard. Tests catch it before deployment, and let you refactor without fear.

**The testing pyramid for data engineering:**
```
          ▲   End-to-end: run the whole pipeline on a small sample, compare to the expected output (few)
         ╱ ╲
        ╱   ╲  Integration: does the code work with a real (test) DB / files / Spark? (some)
       ╱     ╲
      ╱───────╲  Unit: pure functions such as clean_row, parse_date, dedupe (many, and fast)
```
| What to unit test | Example |
|---|---|
| Parsing and cleaning functions | `parse_amount("12a")` is None |
| Business rules | Cancelled orders are excluded from revenue |
| Edge cases | Empty input, NULLs, duplicates, bad dates, unicode |
| Idempotency | Running the load twice gives the same row count |
| Schema | The output has exactly the expected columns and types |

---

## 2. pytest basics

`pip install pytest` (or `uv add --dev pytest`).
```python
# transform.py
def clean_status(raw: str) -> str:
    return raw.strip().upper()

def parse_amount(raw: str):
    raw = (raw or "").strip()
    return int(raw) if raw.isdigit() else None
```
```python
# test_transform.py   ← files named test_*.py; functions named test_*
from transform import clean_status, parse_amount

def test_clean_status_trims_and_uppercases():
    assert clean_status("  delivered ") == "DELIVERED"

def test_parse_amount_valid():
    assert parse_amount("60800") == 60800

def test_parse_amount_invalid_returns_none():
    assert parse_amount("12a") is None
    assert parse_amount("") is None
    assert parse_amount(None) is None
```
```bash
pytest                       # finds and runs every test
pytest -v                    # verbose: one line per test
pytest -k amount             # only tests whose names contain "amount"
pytest -x                    # stop at the first failure
pytest --lf                  # re-run only the last failures
pytest tests/test_transform.py::test_parse_amount_valid   # a single test
```
**A failing test shows exactly what differed:**
```text
    def test_clean_status_trims_and_uppercases():
>       assert clean_status("  delivered ") == "DELIVERED "
E       AssertionError: assert 'DELIVERED' == 'DELIVERED '
E         - DELIVERED
E         + DELIVERED 
```
**Arrange → Act → Assert:** set up the input, call the function, check the result. One behaviour per test, and a name that describes it.

---

## 3. Testing exceptions & floats

```python
import pytest

def validate_amount(x):
    if x < 0:
        raise ValueError(f"negative amount: {x}")
    return x

def test_negative_amount_raises():
    with pytest.raises(ValueError, match="negative amount"):
        validate_amount(-5)

def test_tax_calculation():
    assert 100 * 1.18 == pytest.approx(118.0)     # float comparisons with a tolerance
```

---

## 4. parametrize: many cases, one test

```python
import pytest
from transform import parse_amount

@pytest.mark.parametrize("raw, expected", [
    ("60800", 60800),
    (" 800 ", 800),
    ("", None),
    ("12a", None),
    ("-5", None),
    (None, None),
])
def test_parse_amount(raw, expected):
    assert parse_amount(raw) == expected
```
Each tuple becomes its own test case in the report. It's perfect for "messy input" tables.

---

## 5. Fixtures: reusable setup

```python
import csv, pytest

@pytest.fixture
def sample_rows():
    return [
        {"order_id": "1", "amount": "60800", "status": "DELIVERED"},
        {"order_id": "1", "amount": "60800", "status": "DELIVERED"},   # duplicate
        {"order_id": "2", "amount": "12a",   "status": "shipped"},     # bad amount
    ]

@pytest.fixture
def orders_csv(tmp_path, sample_rows):          # tmp_path: a built-in fixture, a fresh temp folder per test
    path = tmp_path / "orders.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["order_id", "amount", "status"])
        w.writeheader()
        w.writerows(sample_rows)
    return path

def test_reader_counts_rows(orders_csv):        # the fixture is injected by its name
    with open(orders_csv, newline="") as f:
        assert len(list(csv.DictReader(f))) == 3
```
- Fixtures can `yield` (setup → yield the value → teardown), like a context manager.
- `scope="session"` shares an expensive fixture (a SparkSession, a DB container) across all the tests.
- Put shared fixtures in `conftest.py`. pytest finds them automatically.
- Useful built-ins: `tmp_path`, `monkeypatch` (set env vars, patch attributes), `caplog` (check log messages), `capsys` (check printed output).

```python
def test_reads_env(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    import os
    assert os.environ["LOG_LEVEL"] == "DEBUG"    # restored automatically after the test

def test_logs_warning(caplog):
    import logging
    logging.getLogger("etl").warning("rejected 3 rows")
    assert "rejected 3 rows" in caplog.text
```

---

## 6. Mocking external systems

Unit tests must **not** call real APIs, databases or clouds: that's slow, flaky, costs money, or needs credentials. Replace them with **mocks**.
```python
# ingest.py
import requests

def fetch_orders(url: str) -> list[dict]:
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return r.json()["data"]
```
```python
# test_ingest.py
from unittest.mock import Mock, patch
import ingest

def test_fetch_orders_returns_data():
    fake_resp = Mock()
    fake_resp.json.return_value = {"data": [{"order_id": 1}]}
    fake_resp.raise_for_status.return_value = None
    with patch("ingest.requests.get", return_value=fake_resp) as fake_get:   # patch where it's USED
        result = ingest.fetch_orders("https://api.example.com/orders")
    assert result == [{"order_id": 1}]
    fake_get.assert_called_once_with("https://api.example.com/orders", timeout=30)

def test_fetch_orders_raises_on_http_error():
    import requests, pytest
    fake_resp = Mock()
    fake_resp.raise_for_status.side_effect = requests.HTTPError("500")       # simulate a failure
    with patch("ingest.requests.get", return_value=fake_resp):
        with pytest.raises(requests.HTTPError):
            ingest.fetch_orders("https://api.example.com/orders")
```
**Better design = less mocking.** Pass dependencies in (a fetch function, a connection, a clock) instead of creating them inside the function, as in `paginate(fetch_page)` in file 13. Then a test simply passes a fake.

**Testing time-dependent code:** pass `run_date` in as a parameter instead of calling `date.today()` inside the function.

---

## 7. Testing PySpark code (preview for the course)

```python
# conftest.py
import pytest
from pyspark.sql import SparkSession

@pytest.fixture(scope="session")
def spark():
    s = SparkSession.builder.master("local[2]").appName("tests").getOrCreate()
    yield s
    s.stop()

# test_spark_transform.py
from pyspark.sql import functions as F

def add_net_amount(df):                           # the transformation under test
    return df.withColumn("net", F.col("amount") - F.col("discount"))

def test_add_net_amount(spark):
    df = spark.createDataFrame([(1, 100, 10), (2, 50, 0)], "id INT, amount INT, discount INT")
    result = {r["id"]: r["net"] for r in add_net_amount(df).collect()}
    assert result == {1: 90, 2: 50}
```
Write Spark logic as **functions `DataFrame → DataFrame`** so they're testable. The `chispa` library adds `assert_df_equality`. Databricks supports pytest through Repos and Asset Bundles.

---

## 8. Data tests (on the data itself, every run)

Code tests check the logic **before deployment**. **Data tests** check each run's actual data **in production**:
```python
def check_output(rows: list[dict]) -> list[str]:
    problems = []
    ids = [r["order_id"] for r in rows]
    if len(ids) != len(set(ids)):
        problems.append("duplicate order_id")
    if any(r["amount"] is None or r["amount"] < 0 for r in rows):
        problems.append("null or negative amount")
    if not rows:
        problems.append("no rows loaded")
    return problems          # if not empty → fail the run / alert
```
Tools: Great Expectations, Soda, dbt tests, DLT expectations (Chapter 13 of the syllabus).

---

## 9. Code quality tools

| Tool | What it does | Command |
|---|---|---|
| **ruff** | A very fast linter (finds bugs, unused imports, bad patterns) **and** formatter | `ruff check .` · `ruff check --fix .` · `ruff format .` |
| black | Opinionated formatter (ruff format is compatible) | `black .` |
| **mypy** / pyright | Static type checking with your type hints | `mypy src/` |
| pytest-cov | Test coverage report | `pytest --cov=src --cov-report=term-missing` |
| **pre-commit** | Runs these automatically before each `git commit` | `pre-commit install` |

`pyproject.toml` configuration:
```toml
[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]     # errors, pyflakes, import sorting, bugbear, pyupgrade

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-q"

[tool.mypy]
strict = false
ignore_missing_imports = true
```
`.pre-commit-config.yaml`:
```yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.6.9
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format
```
(Check the current `rev` for ruff-pre-commit when you set this up.)

---

## 10. CI: run the tests on every push (GitHub Actions)

```yaml
# .github/workflows/ci.yml
name: ci
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install -r requirements-dev.txt
      - run: ruff check .
      - run: pytest -q
```
A green CI badge plus tests in your GitHub portfolio projects signals "production-ready" to recruiters. Syllabus Chapter 12 (DevOps) expands this into full deployments.

---

## Common mistakes
1. No tests at all ("it worked on my laptop")
2. Tests that call real APIs or production databases
3. Testing only the happy path (no bad data, empty input or duplicates)
4. Huge tests that check many things (hard to see what broke)
5. Functions that are hard to test because they read files, call APIs **and** transform data all in one
6. Patching the wrong import path (patch where the name is *used*)
7. Relying on `date.today()` inside the logic

## Interview questions
1. How do you test a data pipeline?
2. Unit vs integration vs end-to-end tests?
3. What is a pytest fixture? What is `tmp_path`?
4. How do you test code that calls an external API?
5. What is mocking? What are `return_value` and `side_effect`?
6. How do you test PySpark transformations?
7. Code tests vs data quality tests?
8. What do linters and formatters do? Which do you use?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#16-testing-and-code-quality))
1. Write a parametrized test for `parse_date` from file 12, covering valid ISO, valid `dd/mm/yyyy`, `2026-02-30` and `""`.
2. Write a fixture creating a temporary JSONL file with one bad line, and test that your `read_jsonl` (file 10) returns 2 good records and counts 1 bad line.
3. Mock `requests.get` to test a function that returns the number of items in an API response.
4. Write a test proving that an upsert function (file 14) is idempotent using an in-memory SQLite database.
5. Run the mini project's test suite: `cd project && pytest -v` (see file 18).

**Next:** [17-performance-and-concurrency.md](17-performance-and-concurrency.md)
