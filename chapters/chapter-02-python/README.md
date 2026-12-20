# Chapter 2: Python for Data Engineering

> Part of the [Additional Syllabus](../../ADDITIONAL_SYLLABUS.md) (topics not covered in the course).
> Previous: [Chapter 1: SQL & Databases](../chapter-01-sql/README.md) · Next: [Chapter 3: Linux & Shell Scripting (+ Advanced Git)](../chapter-03-linux-shell/README.md)
>
> **Before you start:** Finish Ch 1 (the project loads data into SQLite with SQL). Needs Python 3.11 or newer.

## Why this chapter matters

- **PySpark is Python.** Your course's Phase 2 is PySpark. If you're weak in Python (functions, dicts, lambdas, error handling), every Spark notebook becomes a struggle.
- **Data engineering is more than Spark.** Real jobs mean calling APIs, reading files, writing Airflow DAGs, scripting cloud SDKs (boto3, Azure SDK), writing tests and building small utilities. All of that is plain Python.
- **Interviews test it.** Most data engineering interviews include a Python round: dict/list manipulation, string parsing, file handling, sometimes simple DSA (Chapter 17).
- **Experienced candidates write production-quality code:** logging, retries, config, tests and modules, not one giant notebook. This chapter teaches that.

## How this chapter is organised

### Part 1: Python foundations
| File | What you'll learn | Time |
|---|---|---|
| [01-why-python-and-setup.md](01-why-python-and-setup.md) | Install Python, virtual environments, pip/uv, VS Code, Jupyter, running scripts | 2 hrs |
| [02-basics-variables-types-operators.md](02-basics-variables-types-operators.md) | Variables, numbers, strings, booleans, None, casting, operators, f-strings | 3 hrs |
| [03-control-flow-and-comprehensions.md](03-control-flow-and-comprehensions.md) | if/elif, for/while, range, enumerate, zip, break/continue, comprehensions | 3 hrs |
| [04-data-structures.md](04-data-structures.md) ⭐ | list, tuple, set, dict, nesting, sorting, `collections` (Counter, defaultdict…) | 4 hrs |
| [05-functions.md](05-functions.md) ⭐ | def, arguments, `*args`/`**kwargs`, lambda, scope, type hints, docstrings | 4 hrs |

### Part 2: Intermediate Python
| File | What you'll learn | Time |
|---|---|---|
| [06-strings-and-regex.md](06-strings-and-regex.md) | String methods, parsing, cleaning, regular expressions | 3 hrs |
| [07-files-and-data-formats.md](07-files-and-data-formats.md) ⭐ | Files, pathlib, CSV, JSON, JSON Lines, gzip, large files, Parquet | 4 hrs |
| [08-errors-and-logging.md](08-errors-and-logging.md) ⭐ | Exceptions, custom errors, retries, the `logging` module | 3 hrs |
| [09-oop-and-dataclasses.md](09-oop-and-dataclasses.md) | Classes, inheritance, dunder methods, dataclasses, abstract classes | 4 hrs |
| [10-generators-decorators-context-managers.md](10-generators-decorators-context-managers.md) | Iterators, generators, `yield`, decorators, `with` | 4 hrs |
| [11-modules-packages-config-cli.md](11-modules-packages-config-cli.md) | Imports, packages, project layout, env vars, config files, argparse | 3 hrs |
| [12-datetime-and-timezones.md](12-datetime-and-timezones.md) | datetime, timedelta, parsing, formatting, UTC, zoneinfo | 2 hrs |

### Part 3: Python for data engineering
| File | What you'll learn | Time |
|---|---|---|
| [13-apis-with-requests.md](13-apis-with-requests.md) ⭐ | REST APIs, auth, pagination, retries, rate limits, saving responses | 3 hrs |
| [14-databases-from-python.md](14-databases-from-python.md) | sqlite3, PostgreSQL drivers, SQLAlchemy, parameterized queries, bulk loads, plus graph (Neo4j), vector (Qdrant, pgvector), time-series and NewSQL clients | 3 hrs |
| [15-pandas-essentials.md](15-pandas-essentials.md) | DataFrames, cleaning, groupby, merge, pivot, and the pandas → PySpark mapping | 5 hrs |
| [16-testing-and-code-quality.md](16-testing-and-code-quality.md) ⭐ | pytest, fixtures, parametrize, mocking, ruff/black, type checking | 3 hrs |
| [17-performance-and-concurrency.md](17-performance-and-concurrency.md) | Big-O basics, memory, profiling, threads vs processes vs asyncio, the GIL | 3 hrs |
| [18-mini-project-etl.md](18-mini-project-etl.md) ⭐ | **Build a tested, production-style ETL pipeline** (the code is in [project/](project/)) | 6 hrs |

### Part 4: Practice & interview
| File | What it is |
|---|---|
| [19-exercises.md](19-exercises.md) | 30 data engineering-flavoured exercises (easy → hard) |
| [20-solutions.md](20-solutions.md) | Solutions to every exercise and every "Try it yourself" question |
| [21-interview-questions.md](21-interview-questions.md) | 61 Python interview questions with answers (now including loading embeddings into a vector database) |
| [22-practice-plan-and-checklist.md](22-practice-plan-and-checklist.md) | 5-week plan, practice platforms, completion checklist |

### Practice material
| Folder | Contents |
|---|---|
| [practice-data/](practice-data/) | Messy, realistic files used in the examples: `orders.csv` (duplicates, bad values), `customers.json` (nested, missing keys), `events.jsonl` (one broken line), paginated API pages, `app.log` |
| [project/](project/) | The mini ETL project: runnable code + pytest tests |

## How to study each file
1. **Type every example into a Python REPL or notebook.** Examples starting with `>>>` show exactly what Python prints.
2. **Change the examples.** Break them on purpose and read the error messages. Reading tracebacks is a core skill.
3. **Do the "Try it yourself" questions** before moving on (answers in [20-solutions.md](20-solutions.md)).
4. **Look at the "In PySpark" notes.** They connect each concept to what you'll write in the course.
5. **Python version:** use **Python 3.11 or newer** (Databricks runtimes ship 3.10–3.12). Everything here works on 3.10+.

## Learning path
```
01 Setup ─► 02 Basics ─► 03 Control flow ─► 04 Data structures ⭐ ─► 05 Functions ⭐
                                                                          │
      ┌───────────────────────────────────────────────────────────────────┘
      ▼
06 Strings ─► 07 Files ⭐ ─► 08 Errors/logging ⭐ ─► 09 OOP ─► 10 Generators/decorators ─► 11 Modules/config ─► 12 Datetime
                                                                                                   │
      ┌────────────────────────────────────────────────────────────────────────────────────────────┘
      ▼
13 APIs ⭐ ─► 14 Databases ─► 15 pandas ─► 16 Testing ⭐ ─► 17 Performance ─► 18 MINI PROJECT ⭐
                                                                                  │
                                                         19 Exercises ─► 21 Interview Q ─► 22 Checklist
```
