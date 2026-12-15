# 22: 5-Week Practice Plan & Completion Checklist

## Daily routine (about 1.5–2 hours, alongside the course)
| Time | Activity |
|---|---|
| 45 min | One topic file: type and run every example; break things on purpose |
| 30 min | The "Try it yourself" questions for that file |
| 30 min | 1–2 coding problems (see the platforms below) |
| 10 min | Review yesterday's "Common mistakes" section |

## 5-week plan
| Week | Topic files | Coding practice | Milestone |
|---|---|---|---|
| 1 | 01 Setup, 02 Basics, 03 Control flow, 04 Data structures ⭐ | HackerRank Python (Basic Data Types, Strings) + exercises E1–E10 | A venv set up, plus the first script reading `orders.csv` |
| 2 | 05 Functions ⭐, 06 Strings/regex, 07 Files ⭐, 08 Errors/logging ⭐ | LeetCode Easy: arrays, strings, hashmaps (15 problems) + M1–M4 | A script that cleans `orders.csv` with quarantine + logging |
| 3 | 09 OOP, 10 Generators/decorators, 11 Modules/config, 12 Datetime | 15 more Easy/Medium problems + M5–M12 | Your own `@retry` decorator and a generator pipeline |
| 4 | 13 APIs ⭐, 14 Databases, 15 pandas, 16 Testing ⭐, 17 Performance | H1–H4 + mock-test an API function | Ingest the public API (jsonplaceholder) to JSONL + SQLite, with tests |
| 5 | 18 Mini project ⭐ (study, run, then do 2–3 extensions), 21 Interview Q | H5–H8 + 2 timed mock interviews | **The mini project on GitHub** with a README, tests and CI |

**Connect it to the course:** when the course reaches **PySpark (Phase 2)**, revisit the "In PySpark" section of every file, and the pandas → PySpark cheat sheet in file 15.

## Practice platforms
| Platform | Best for |
|---|---|
| **HackerRank: Python track** | Syntax fundamentals; many service-based companies screen with HackerRank |
| **LeetCode** (Easy → Medium: arrays, strings, hash maps, two pointers, sliding window) | Product-company coding rounds (Chapter 17 of the syllabus goes deeper on DSA) |
| **Exercism: Python track** | Mentored practice, idiomatic Python |
| **Real Python** (articles) | Deep explanations of specific topics |
| **The official Python tutorial** (docs.python.org/3/tutorial) | An authoritative reference |
| **Your own data** | Download a public dataset (Kaggle, data.gov.in) and write a clean → validate → load script |

## Chapter 2 completion checklist

### Foundations
- [ ] I can create a venv, install pinned packages and run scripts and modules
- [ ] I can read a traceback and find the failing line
- [ ] I know the core types, casting, f-strings, truthiness, and `is` vs `==`
- [ ] I write loops with `enumerate`/`zip` and use comprehensions confidently
- [ ] I choose the right data structure (list/tuple/set/dict) and know their Big-O
- [ ] I can group, count, sort by several keys and flatten nested dicts without looking anything up
- [ ] I write functions with defaults, `*args`/`**kwargs`, type hints and docstrings, and I avoid mutable defaults

### Intermediate
- [ ] I can clean strings and use regex to extract and validate values
- [ ] I read and write CSV/JSON/JSONL correctly, stream large files and handle encodings
- [ ] I catch specific exceptions, quarantine bad records and implement retries with backoff
- [ ] I use `logging` with levels and formats, never `print`, in pipelines
- [ ] I can write a class, a dataclass with validation and an abstract base class
- [ ] I can write generators, decorators (including ones with arguments) and context managers
- [ ] I structure code as a package, load layered config and keep secrets out of code
- [ ] I parse, format and convert dates and time zones correctly (UTC!)

### Data engineering
- [ ] I can ingest a paginated API with timeouts, retries, auth from env vars and raw landing
- [ ] I use parameterized SQL, bulk inserts, transactions and idempotent upserts from Python
- [ ] I can query a graph database (neo4j driver) and a vector database (qdrant-client or pgvector) from Python, and load embeddings with a safe upsert
- [ ] I can clean, group and join data in pandas, and translate it to PySpark
- [ ] I write pytest tests with fixtures, parametrize and mocks
- [ ] I know when to use threads, processes or asyncio, or to hand the work to Spark/SQL
- [ ] I ran the mini project and its tests, and implemented at least 2 extensions

### Practice
- [ ] All "Try it yourself" questions done
- [ ] All 30 exercises done
- [ ] 50+ coding problems solved on a platform
- [ ] The mini project on GitHub (README + tests + CI)
- [ ] All 61 interview questions answered aloud

---

**Next chapter:** [Chapter 3: Linux & Shell Scripting](../chapter-03-linux-shell/README.md)
