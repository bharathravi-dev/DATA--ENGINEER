# 01: Why Python & Setting Up

## What you'll learn
- Where Python is used in data engineering
- How Python runs your code (interpreter, REPL, scripts, notebooks)
- Installing Python the right way, plus **virtual environments**
- Installing packages with pip / uv, and pinning versions
- A professional editor setup (VS Code) and Jupyter
- How to read an error message (traceback)

---

## 1. Where Python fits in data engineering

```
 ┌───────────── Things a data engineer writes in Python ─────────────┐
 │ • PySpark jobs (Databricks / EMR / Dataproc notebooks and scripts)  │
 │ • API ingestion scripts (requests → JSON → S3/ADLS → Bronze)        │
 │ • Airflow DAGs (orchestration is Python code)                       │
 │ • Cloud automation (boto3 for AWS, azure-sdk, google-cloud SDKs)    │
 │ • Data quality checks (Great Expectations, custom validators)       │
 │ • Utilities: file renamers, schema comparers, log parsers           │
 │ • Unit tests for pipelines (pytest)                                 │
 │ • Small data work with pandas / Polars, and Kafka producers/consumers │
 └─────────────────────────────────────────────────────────────────────┘
```
**Why Python, not Java or Scala?** It's readable, has a huge library ecosystem, is the main language of Databricks notebooks and Airflow, and is the language of AI/ML. Scala still exists in older Spark codebases, but most new data engineering work is Python and SQL.

---

## 2. How Python runs code

Python is an **interpreted** language: the `python` program (the interpreter) reads your code and executes it line by line. There's no separate compile step you have to run. (Technically it compiles to bytecode, the `.pyc` files, automatically.)

| Way to run | How | Use for |
|---|---|---|
| **REPL** (interactive shell) | Type `python3`, then type code; `>>>` is the prompt | Quick experiments |
| **Script** | `python3 my_script.py` | Real programs, pipelines |
| **Module** | `python3 -m package.module` | Running code inside a package (Chapter 11) |
| **Notebook** | Jupyter / Databricks / VS Code notebooks, cell by cell | Exploration, PySpark development |

```text
$ python3
>>> 2 + 3
5
>>> print("Hello, data engineer")
Hello, data engineer
```
Type `exit()` or press Ctrl+D to leave the REPL.

> In this chapter, examples that start with `>>>` show the code on the `>>>` lines, and the line(s) underneath show exactly what Python prints.

---

## 3. Installing Python

| OS | Recommended |
|---|---|
| macOS | `brew install python@3.12` (or use **uv**, below). Don't use the old system `/usr/bin/python3` for projects. |
| Windows | python.org installer (tick "Add to PATH"), or `winget install Python.Python.3.12` |
| Linux | `sudo apt install python3 python3-venv python3-pip` |

Check:
```bash
python3 --version        # Python 3.12.x
which python3            # where it's installed
```

---

## 4. ⭐ Virtual environments: one per project

**Problem:** project A needs `pandas 1.5`, and project B needs `pandas 2.2`. If you install everything globally, one of them breaks.
**Solution:** a **virtual environment (venv)** is a private folder with its own Python and packages for one project.

```
my-project/
├── .venv/               ← private Python + packages (never commit this to Git)
├── requirements.txt     ← the list of packages the project needs
└── src/…
```

### With the built-in venv + pip
```bash
cd my-project
python3 -m venv .venv                 # create it
source .venv/bin/activate             # activate it (Windows: .venv\Scripts\activate)
python -m pip install --upgrade pip
pip install requests pandas pyarrow   # installs into .venv only
pip freeze > requirements.txt         # save exact versions
deactivate                            # leave the venv
# Recreate on another machine:
pip install -r requirements.txt
```

### With uv (modern, very fast; becoming the industry default)
```bash
# install uv once: https://docs.astral.sh/uv/
uv init my-project && cd my-project   # creates pyproject.toml
uv add requests pandas pyarrow        # adds dependencies + creates .venv + a lock file
uv run python main.py                 # runs inside the project's environment
uv add --dev pytest ruff              # development-only tools
uv python install 3.12                # uv can even install Python versions
```

| File | Purpose |
|---|---|
| `requirements.txt` | Simple list of packages (`requests==2.32.3`) |
| `pyproject.toml` | Modern project file: name, version, dependencies, tool settings |
| `uv.lock` / `poetry.lock` | Exact resolved versions of everything, for reproducible installs |

**Version pinning:** `requests==2.32.3` (exact), `requests>=2.31,<3` (a range). In production pipelines, pin exact versions or use a lock file. An unpinned library upgrading itself is a classic "it worked yesterday" failure.

> **Databricks note:** clusters come with many libraries preinstalled (pandas, pyarrow, requests…). You add others with `%pip install package==x.y` in a notebook, or with cluster/job libraries. Check the runtime's release notes for the exact versions.

---

## 5. Editor setup (VS Code)

1. Install **VS Code** plus the extensions **Python**, **Pylance**, **Ruff** and **Jupyter**.
2. Open your project folder → `Cmd/Ctrl+Shift+P` → "Python: Select Interpreter" → choose `.venv`.
3. Turn on format-on-save with Ruff (Chapter 16).
4. Use the debugger: click left of a line number to set a **breakpoint**, then press F5. Step through the code and inspect the variables. Debugging beats adding 50 `print`s.

**Jupyter locally:** `uv add --dev jupyter` then `uv run jupyter lab`, or open a `.ipynb` file in VS Code.

---

## 6. Your first script

```python
# hello_pipeline.py
"""A tiny script: count orders per status from a CSV file."""
import csv
from collections import Counter

def main():
    with open("practice-data/orders.csv", newline="") as f:
        statuses = [row["status"].strip().upper() for row in csv.DictReader(f)]
    for status, count in Counter(statuses).most_common():
        print(f"{status:<10} {count}")

if __name__ == "__main__":      # run main() only when executed directly (Chapter 11)
    main()
```
```bash
python3 hello_pipeline.py
```
```text
DELIVERED  9
CANCELLED  1
SHIPPED    1
PENDING    1
```
Don't worry about understanding every line yet. By the end of file 07 you will.

---

## 7. Reading a traceback (a skill you use every day)

```python
orders = {"1": 60800}
print(orders[1])
```
```text
Traceback (most recent call last):
  File "demo.py", line 2, in <module>
    print(orders[1])
          ~~~~~~^^^
KeyError: 1
```
**Read from the bottom up:**
1. **Last line = the error type and message:** `KeyError: 1` means key `1` (the integer) isn't in the dict. The key is the string `"1"`!
2. **The lines above show where it happened:** the file, line 2.
3. With many frames, look for the **first frame in *your* code** (not in library code).

| Common error | Usual cause |
|---|---|
| `SyntaxError` | Typo, a missing colon or bracket |
| `IndentationError` | Mixed or wrong indentation |
| `NameError` | Variable not defined (or misspelled) |
| `TypeError` | Wrong type, e.g. `"5" + 5` |
| `ValueError` | Right type, bad value, e.g. `int("12a")` |
| `KeyError` / `IndexError` | Missing dict key / list index out of range |
| `AttributeError` | Calling a method that doesn't exist on the object (often on `None`) |
| `ModuleNotFoundError` | Package not installed in the **active** environment |
| `FileNotFoundError` | Wrong path, or running from a different folder (check your current folder) |

---

## Common mistakes
1. Installing packages globally instead of in a venv
2. `pip install` going into a different Python than the one you run (use `python -m pip install …`)
3. Committing `.venv/` to Git (add it to `.gitignore`)
4. Not pinning versions in production
5. Running a script from the wrong folder, so relative file paths break

## Interview questions
1. What is a virtual environment, and why use one?
2. `requirements.txt` vs `pyproject.toml` vs a lock file?
3. Is Python compiled or interpreted?
4. How do you install a specific package version on a Databricks cluster?
5. What does `if __name__ == "__main__":` do?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#01-why-python-and-setup))
1. Create a project folder with a venv, install `requests`, and save `requirements.txt`. What's inside it?
2. Run the `hello_pipeline.py` script from the chapter folder. Then run it from inside `practice-data/`. What happens, and why?
3. Trigger each of these errors on purpose in the REPL: `NameError`, `TypeError`, `ValueError`, `KeyError`, `IndexError`.

**Next:** [02-basics-variables-types-operators.md](02-basics-variables-types-operators.md)
