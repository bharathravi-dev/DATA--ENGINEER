# Study Plan: 1 Hour a Day

A day-by-day plan for the whole course, Chapters 1 to 38, at **one hour a day**. Each day is about 60 minutes of reading, typing the examples and running the lab. Lessons longer than an hour are split into parts across days, and every 7th day is a review day.

**In total:** 957 days (about 31 months, or 2.6 years). That is 821 study days and 136 review days.

## How to use this plan

1. Do the day's item, then tick it here or mark it **Done** in the [Progress Tracker](Data%20Engineering%20Notes%20-%20Progress%20Tracker.xlsx).
2. Type the code yourself and run every lab. Reading alone does not stick.
3. Missed a day? Just carry on from where you stopped. The day numbers are a guide, not a deadline.
4. On review days, re-read your notes for the week, redo one exercise you found hard, and catch up on anything left over.
5. Before you start, set up your laptop with [Chapter 0](DATA_ENGINEERING_ROADMAP.md#chapter-0-prerequisites--software-setup-).
6. A day marked "(part 2 of 3)" means you continue the same lesson from where you stopped yesterday.

## The plan at a glance

| Part | Chapters | Days | Finish around | Note |
|---|---|---|---|---|
| A. Foundations | 1–4 | 1–231 | month 8 | SQL, Python, Linux, data modelling |
| B. Phase 1: Big data, Databricks, Delta | 5–7 | 232–361 | month 12 | Ends with Project 1 |
| C. Phase 2: Spark | 8–12 | 362–470 | month 15 | Ends with Project 2 and the resume checkpoint (roadmap Part D) |
| E. Advanced: streaming, orchestration, cloud, quality, AI | 13–21 | 471–621 | month 20 | Ch 15 is optional; in Ch 18 pick one cloud |
| F. Interview preparation | 22–24 | 622–670 | month 22 |  |
| G. Architect skills | 25–28 | 671–738 | month 24 |  |
| H. Gap fill: deeper tools and extra platforms | 29–38 | 739–957 | month 31 | Pick by job target |

**Milestone:** by **day 470** (about month 15) you finish Projects 1 and 2 and the resume checkpoint (Chapter 12, lesson 13). That is the "job-ready junior" level in the roadmap, so you can start applying from there while you continue.

## Ways to make it shorter

- **Skip Chapter 15 (Cassandra)** if your target jobs don't ask for it. That saves about 11 days.
- **Chapter 18: pick ONE cloud.** The AWS lessons take about 4 hrs, Azure about 3 hrs and GCP about 1 hr. Do only your cloud's lessons and skip the others.
- **Gap fill (Part H): pick by job target.** Snowflake (Ch 32, 17 days), GCP (Ch 33, 20 days) and Azure Fabric (Ch 34, 21 days) are deep dives. Do the one that matches the jobs you want first.
- **Have 2 hours at the weekend?** Do two days' items on Saturday and on Sunday. Do that every week and you finish about 20% sooner.

---

## Part A: Foundations

*SQL, Python, Linux, data modelling*

### Chapter 1: SQL & Databases

Days 1–54 · about 48 hours · [chapter README](chapters/chapter-01-sql/README.md)

- [ ] **Day 1** · [00: The Big Picture](chapters/chapter-01-sql/00-big-picture.md) + [01: Introduction to Databases](chapters/chapter-01-sql/01-introduction-to-databases.md) (part 1 of 3)
- [ ] **Day 2** · [01: Introduction to Databases](chapters/chapter-01-sql/01-introduction-to-databases.md) (part 2 of 3)
- [ ] **Day 3** · [01: Introduction to Databases](chapters/chapter-01-sql/01-introduction-to-databases.md) (part 3 of 3) + [02: Setup & Sample Data](chapters/chapter-01-sql/02-setup-and-sample-data.md) (part 1 of 2)
- [ ] **Day 4** · [02: Setup & Sample Data](chapters/chapter-01-sql/02-setup-and-sample-data.md) (part 2 of 2)
- [ ] **Day 5** · [03: How a Query Executes (Logical Order)](chapters/chapter-01-sql/03-query-execution-order.md)
- [ ] **Day 6** · [04: SELECT, Filtering & Sorting](chapters/chapter-01-sql/04-select-filter-sort.md) (part 1 of 3)
- [ ] **Day 7** · 🔁 Review day (week 1): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 8** · [04: SELECT, Filtering & Sorting](chapters/chapter-01-sql/04-select-filter-sort.md) (part 2 of 3)
- [ ] **Day 9** · [04: SELECT, Filtering & Sorting](chapters/chapter-01-sql/04-select-filter-sort.md) (part 3 of 3)
- [ ] **Day 10** · [05: NULL Handling](chapters/chapter-01-sql/05-null-handling.md) (part 1 of 2)
- [ ] **Day 11** · [05: NULL Handling](chapters/chapter-01-sql/05-null-handling.md) (part 2 of 2)
- [ ] **Day 12** · [06: Aggregations, GROUP BY & HAVING](chapters/chapter-01-sql/06-aggregations-group-by.md) (part 1 of 3)
- [ ] **Day 13** · [06: Aggregations, GROUP BY & HAVING](chapters/chapter-01-sql/06-aggregations-group-by.md) (part 2 of 3)
- [ ] **Day 14** · 🔁 Review day (week 2): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 15** · [06: Aggregations, GROUP BY & HAVING](chapters/chapter-01-sql/06-aggregations-group-by.md) (part 3 of 3)
- [ ] **Day 16** · [07: String, Date, Number & Conversion Functions](chapters/chapter-01-sql/07-string-date-functions.md) (part 1 of 3)
- [ ] **Day 17** · [07: String, Date, Number & Conversion Functions](chapters/chapter-01-sql/07-string-date-functions.md) (part 2 of 3)
- [ ] **Day 18** · [07: String, Date, Number & Conversion Functions](chapters/chapter-01-sql/07-string-date-functions.md) (part 3 of 3)
- [ ] **Day 19** · [08: Joins](chapters/chapter-01-sql/08-joins.md) (part 1 of 4)
- [ ] **Day 20** · [08: Joins](chapters/chapter-01-sql/08-joins.md) (part 2 of 4)
- [ ] **Day 21** · 🔁 Review day (week 3): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 22** · [08: Joins](chapters/chapter-01-sql/08-joins.md) (part 3 of 4)
- [ ] **Day 23** · [08: Joins](chapters/chapter-01-sql/08-joins.md) (part 4 of 4)
- [ ] **Day 24** · [09: Subqueries & CTEs](chapters/chapter-01-sql/09-subqueries-and-ctes.md) (part 1 of 3)
- [ ] **Day 25** · [09: Subqueries & CTEs](chapters/chapter-01-sql/09-subqueries-and-ctes.md) (part 2 of 3)
- [ ] **Day 26** · [09: Subqueries & CTEs](chapters/chapter-01-sql/09-subqueries-and-ctes.md) (part 3 of 3)
- [ ] **Day 27** · [10: Window Functions ⭐](chapters/chapter-01-sql/10-window-functions.md) (part 1 of 5)
- [ ] **Day 28** · 🔁 Review day (week 4): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 29** · [10: Window Functions ⭐](chapters/chapter-01-sql/10-window-functions.md) (part 2 of 5)
- [ ] **Day 30** · [10: Window Functions ⭐](chapters/chapter-01-sql/10-window-functions.md) (part 3 of 5)
- [ ] **Day 31** · [10: Window Functions ⭐](chapters/chapter-01-sql/10-window-functions.md) (part 4 of 5)
- [ ] **Day 32** · [10: Window Functions ⭐](chapters/chapter-01-sql/10-window-functions.md) (part 5 of 5)
- [ ] **Day 33** · [11: Set Operations & Pivot / Unpivot](chapters/chapter-01-sql/11-set-operations-and-pivot.md) (part 1 of 2)
- [ ] **Day 34** · [11: Set Operations & Pivot / Unpivot](chapters/chapter-01-sql/11-set-operations-and-pivot.md) (part 2 of 2)
- [ ] **Day 35** · 🔁 Review day (week 5): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 36** · [12: DDL, DML, MERGE & Permissions](chapters/chapter-01-sql/12-ddl-dml-merge.md) (part 1 of 3)
- [ ] **Day 37** · [12: DDL, DML, MERGE & Permissions](chapters/chapter-01-sql/12-ddl-dml-merge.md) (part 2 of 3)
- [ ] **Day 38** · [12: DDL, DML, MERGE & Permissions](chapters/chapter-01-sql/12-ddl-dml-merge.md) (part 3 of 3)
- [ ] **Day 39** · [13: Views, Temp Tables, Transactions & ACID](chapters/chapter-01-sql/13-views-transactions-acid.md) (part 1 of 2)
- [ ] **Day 40** · [13: Views, Temp Tables, Transactions & ACID](chapters/chapter-01-sql/13-views-transactions-acid.md) (part 2 of 2)
- [ ] **Day 41** · [14: Indexes & Query Performance](chapters/chapter-01-sql/14-indexes-and-performance.md) (part 1 of 3)
- [ ] **Day 42** · 🔁 Review day (week 6): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 43** · [14: Indexes & Query Performance](chapters/chapter-01-sql/14-indexes-and-performance.md) (part 2 of 3)
- [ ] **Day 44** · [14: Indexes & Query Performance](chapters/chapter-01-sql/14-indexes-and-performance.md) (part 3 of 3)
- [ ] **Day 45** · [15: SQL Interview Patterns ⭐](chapters/chapter-01-sql/15-interview-patterns.md) (part 1 of 5)
- [ ] **Day 46** · [15: SQL Interview Patterns ⭐](chapters/chapter-01-sql/15-interview-patterns.md) (part 2 of 5)
- [ ] **Day 47** · [15: SQL Interview Patterns ⭐](chapters/chapter-01-sql/15-interview-patterns.md) (part 3 of 5)
- [ ] **Day 48** · [15: SQL Interview Patterns ⭐](chapters/chapter-01-sql/15-interview-patterns.md) (part 4 of 5)
- [ ] **Day 49** · 🔁 Review day (week 7): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 50** · [15: SQL Interview Patterns ⭐](chapters/chapter-01-sql/15-interview-patterns.md) (part 5 of 5)
- [ ] **Day 51** · [16: Practice Exercises](chapters/chapter-01-sql/16-exercises.md) (part 1 of 2)
- [ ] **Day 52** · [16: Practice Exercises](chapters/chapter-01-sql/16-exercises.md) (part 2 of 2)
- [ ] **Day 53** · [17: Solutions](chapters/chapter-01-sql/17-solutions.md) + [18: SQL & Database Interview Questions (with answers)](chapters/chapter-01-sql/18-interview-questions.md) (part 1 of 2)
- [ ] **Day 54** · [18: SQL & Database Interview Questions (with answers)](chapters/chapter-01-sql/18-interview-questions.md) (part 2 of 2) + [19: 6-Week Practice Plan & Completion Checklist](chapters/chapter-01-sql/19-practice-plan-and-checklist.md)

### Chapter 2: Python for Data Engineering

Days 55–131 · about 66 hours · [chapter README](chapters/chapter-02-python/README.md)

- [ ] **Day 55** · [01: Why Python & Setting Up](chapters/chapter-02-python/01-why-python-and-setup.md) (part 1 of 2)
- [ ] **Day 56** · 🔁 Review day (week 8): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 57** · [01: Why Python & Setting Up](chapters/chapter-02-python/01-why-python-and-setup.md) (part 2 of 2)
- [ ] **Day 58** · [02: Basics: Variables, Types & Operators](chapters/chapter-02-python/02-basics-variables-types-operators.md) (part 1 of 3)
- [ ] **Day 59** · [02: Basics: Variables, Types & Operators](chapters/chapter-02-python/02-basics-variables-types-operators.md) (part 2 of 3)
- [ ] **Day 60** · [02: Basics: Variables, Types & Operators](chapters/chapter-02-python/02-basics-variables-types-operators.md) (part 3 of 3)
- [ ] **Day 61** · [03: Control Flow & Comprehensions](chapters/chapter-02-python/03-control-flow-and-comprehensions.md) (part 1 of 3)
- [ ] **Day 62** · [03: Control Flow & Comprehensions](chapters/chapter-02-python/03-control-flow-and-comprehensions.md) (part 2 of 3)
- [ ] **Day 63** · 🔁 Review day (week 9): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 64** · [03: Control Flow & Comprehensions](chapters/chapter-02-python/03-control-flow-and-comprehensions.md) (part 3 of 3)
- [ ] **Day 65** · [04: Data Structures ⭐](chapters/chapter-02-python/04-data-structures.md) (part 1 of 4)
- [ ] **Day 66** · [04: Data Structures ⭐](chapters/chapter-02-python/04-data-structures.md) (part 2 of 4)
- [ ] **Day 67** · [04: Data Structures ⭐](chapters/chapter-02-python/04-data-structures.md) (part 3 of 4)
- [ ] **Day 68** · [04: Data Structures ⭐](chapters/chapter-02-python/04-data-structures.md) (part 4 of 4)
- [ ] **Day 69** · [05: Functions ⭐](chapters/chapter-02-python/05-functions.md) (part 1 of 4)
- [ ] **Day 70** · 🔁 Review day (week 10): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 71** · [05: Functions ⭐](chapters/chapter-02-python/05-functions.md) (part 2 of 4)
- [ ] **Day 72** · [05: Functions ⭐](chapters/chapter-02-python/05-functions.md) (part 3 of 4)
- [ ] **Day 73** · [05: Functions ⭐](chapters/chapter-02-python/05-functions.md) (part 4 of 4)
- [ ] **Day 74** · [06: Strings & Regular Expressions](chapters/chapter-02-python/06-strings-and-regex.md) (part 1 of 3)
- [ ] **Day 75** · [06: Strings & Regular Expressions](chapters/chapter-02-python/06-strings-and-regex.md) (part 2 of 3)
- [ ] **Day 76** · [06: Strings & Regular Expressions](chapters/chapter-02-python/06-strings-and-regex.md) (part 3 of 3)
- [ ] **Day 77** · 🔁 Review day (week 11): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 78** · [07: Files & Data Formats ⭐](chapters/chapter-02-python/07-files-and-data-formats.md) (part 1 of 4)
- [ ] **Day 79** · [07: Files & Data Formats ⭐](chapters/chapter-02-python/07-files-and-data-formats.md) (part 2 of 4)
- [ ] **Day 80** · [07: Files & Data Formats ⭐](chapters/chapter-02-python/07-files-and-data-formats.md) (part 3 of 4)
- [ ] **Day 81** · [07: Files & Data Formats ⭐](chapters/chapter-02-python/07-files-and-data-formats.md) (part 4 of 4)
- [ ] **Day 82** · [08: Errors, Exceptions & Logging ⭐](chapters/chapter-02-python/08-errors-and-logging.md) (part 1 of 3)
- [ ] **Day 83** · [08: Errors, Exceptions & Logging ⭐](chapters/chapter-02-python/08-errors-and-logging.md) (part 2 of 3)
- [ ] **Day 84** · 🔁 Review day (week 12): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 85** · [08: Errors, Exceptions & Logging ⭐](chapters/chapter-02-python/08-errors-and-logging.md) (part 3 of 3)
- [ ] **Day 86** · [09: Object-Oriented Programming & Dataclasses](chapters/chapter-02-python/09-oop-and-dataclasses.md) (part 1 of 4)
- [ ] **Day 87** · [09: Object-Oriented Programming & Dataclasses](chapters/chapter-02-python/09-oop-and-dataclasses.md) (part 2 of 4)
- [ ] **Day 88** · [09: Object-Oriented Programming & Dataclasses](chapters/chapter-02-python/09-oop-and-dataclasses.md) (part 3 of 4)
- [ ] **Day 89** · [09: Object-Oriented Programming & Dataclasses](chapters/chapter-02-python/09-oop-and-dataclasses.md) (part 4 of 4)
- [ ] **Day 90** · [10: Iterators, Generators, Decorators & Context Managers](chapters/chapter-02-python/10-generators-decorators-context-managers.md) (part 1 of 4)
- [ ] **Day 91** · 🔁 Review day (week 13): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 92** · [10: Iterators, Generators, Decorators & Context Managers](chapters/chapter-02-python/10-generators-decorators-context-managers.md) (part 2 of 4)
- [ ] **Day 93** · [10: Iterators, Generators, Decorators & Context Managers](chapters/chapter-02-python/10-generators-decorators-context-managers.md) (part 3 of 4)
- [ ] **Day 94** · [10: Iterators, Generators, Decorators & Context Managers](chapters/chapter-02-python/10-generators-decorators-context-managers.md) (part 4 of 4)
- [ ] **Day 95** · [11: Modules, Packages, Configuration & CLIs](chapters/chapter-02-python/11-modules-packages-config-cli.md) (part 1 of 3)
- [ ] **Day 96** · [11: Modules, Packages, Configuration & CLIs](chapters/chapter-02-python/11-modules-packages-config-cli.md) (part 2 of 3)
- [ ] **Day 97** · [11: Modules, Packages, Configuration & CLIs](chapters/chapter-02-python/11-modules-packages-config-cli.md) (part 3 of 3)
- [ ] **Day 98** · 🔁 Review day (week 14): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 99** · [12: Dates, Times & Time Zones](chapters/chapter-02-python/12-datetime-and-timezones.md) (part 1 of 2)
- [ ] **Day 100** · [12: Dates, Times & Time Zones](chapters/chapter-02-python/12-datetime-and-timezones.md) (part 2 of 2)
- [ ] **Day 101** · [13: Working with APIs (requests) ⭐](chapters/chapter-02-python/13-apis-with-requests.md) (part 1 of 3)
- [ ] **Day 102** · [13: Working with APIs (requests) ⭐](chapters/chapter-02-python/13-apis-with-requests.md) (part 2 of 3)
- [ ] **Day 103** · [13: Working with APIs (requests) ⭐](chapters/chapter-02-python/13-apis-with-requests.md) (part 3 of 3)
- [ ] **Day 104** · [14: Databases from Python](chapters/chapter-02-python/14-databases-from-python.md) (part 1 of 3)
- [ ] **Day 105** · 🔁 Review day (week 15): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 106** · [14: Databases from Python](chapters/chapter-02-python/14-databases-from-python.md) (part 2 of 3)
- [ ] **Day 107** · [14: Databases from Python](chapters/chapter-02-python/14-databases-from-python.md) (part 3 of 3)
- [ ] **Day 108** · [15: pandas Essentials (and the pandas → PySpark Mapping)](chapters/chapter-02-python/15-pandas-essentials.md) (part 1 of 5)
- [ ] **Day 109** · [15: pandas Essentials (and the pandas → PySpark Mapping)](chapters/chapter-02-python/15-pandas-essentials.md) (part 2 of 5)
- [ ] **Day 110** · [15: pandas Essentials (and the pandas → PySpark Mapping)](chapters/chapter-02-python/15-pandas-essentials.md) (part 3 of 5)
- [ ] **Day 111** · [15: pandas Essentials (and the pandas → PySpark Mapping)](chapters/chapter-02-python/15-pandas-essentials.md) (part 4 of 5)
- [ ] **Day 112** · 🔁 Review day (week 16): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 113** · [15: pandas Essentials (and the pandas → PySpark Mapping)](chapters/chapter-02-python/15-pandas-essentials.md) (part 5 of 5)
- [ ] **Day 114** · [16: Testing & Code Quality ⭐](chapters/chapter-02-python/16-testing-and-code-quality.md) (part 1 of 3)
- [ ] **Day 115** · [16: Testing & Code Quality ⭐](chapters/chapter-02-python/16-testing-and-code-quality.md) (part 2 of 3)
- [ ] **Day 116** · [16: Testing & Code Quality ⭐](chapters/chapter-02-python/16-testing-and-code-quality.md) (part 3 of 3)
- [ ] **Day 117** · [17: Performance & Concurrency](chapters/chapter-02-python/17-performance-and-concurrency.md) (part 1 of 3)
- [ ] **Day 118** · [17: Performance & Concurrency](chapters/chapter-02-python/17-performance-and-concurrency.md) (part 2 of 3)
- [ ] **Day 119** · 🔁 Review day (week 17): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 120** · [17: Performance & Concurrency](chapters/chapter-02-python/17-performance-and-concurrency.md) (part 3 of 3)
- [ ] **Day 121** · [18: Mini Project: A Production-Style ETL Pipeline ⭐](chapters/chapter-02-python/18-mini-project-etl.md) (part 1 of 6)
- [ ] **Day 122** · [18: Mini Project: A Production-Style ETL Pipeline ⭐](chapters/chapter-02-python/18-mini-project-etl.md) (part 2 of 6)
- [ ] **Day 123** · [18: Mini Project: A Production-Style ETL Pipeline ⭐](chapters/chapter-02-python/18-mini-project-etl.md) (part 3 of 6)
- [ ] **Day 124** · [18: Mini Project: A Production-Style ETL Pipeline ⭐](chapters/chapter-02-python/18-mini-project-etl.md) (part 4 of 6)
- [ ] **Day 125** · [18: Mini Project: A Production-Style ETL Pipeline ⭐](chapters/chapter-02-python/18-mini-project-etl.md) (part 5 of 6)
- [ ] **Day 126** · 🔁 Review day (week 18): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 127** · [18: Mini Project: A Production-Style ETL Pipeline ⭐](chapters/chapter-02-python/18-mini-project-etl.md) (part 6 of 6)
- [ ] **Day 128** · [19: Practice Exercises](chapters/chapter-02-python/19-exercises.md) (part 1 of 2)
- [ ] **Day 129** · [19: Practice Exercises](chapters/chapter-02-python/19-exercises.md) (part 2 of 2)
- [ ] **Day 130** · [20: Solutions](chapters/chapter-02-python/20-solutions.md) + [21: Python Interview Questions (with answers)](chapters/chapter-02-python/21-interview-questions.md) (part 1 of 2)
- [ ] **Day 131** · [21: Python Interview Questions (with answers)](chapters/chapter-02-python/21-interview-questions.md) (part 2 of 2) + [22: 5-Week Practice Plan & Completion Checklist](chapters/chapter-02-python/22-practice-plan-and-checklist.md)

### Chapter 3: Linux & Shell Scripting (+ Advanced Git)

Days 132–184 · about 45 hours · [chapter README](chapters/chapter-03-linux-shell/README.md)

- [ ] **Day 132** · [01: Why Linux & Setting Up Your Terminal](chapters/chapter-03-linux-shell/01-why-linux-and-setup.md)
- [ ] **Day 133** · 🔁 Review day (week 19): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 134** · [02: The Filesystem & Navigation](chapters/chapter-03-linux-shell/02-filesystem-and-navigation.md) (part 1 of 2)
- [ ] **Day 135** · [02: The Filesystem & Navigation](chapters/chapter-03-linux-shell/02-filesystem-and-navigation.md) (part 2 of 2)
- [ ] **Day 136** · [03: File Operations](chapters/chapter-03-linux-shell/03-file-operations.md) (part 1 of 2)
- [ ] **Day 137** · [03: File Operations](chapters/chapter-03-linux-shell/03-file-operations.md) (part 2 of 2)
- [ ] **Day 138** · [04: Viewing & Inspecting Files](chapters/chapter-03-linux-shell/04-viewing-files.md)
- [ ] **Day 139** · [05: Text Processing ⭐](chapters/chapter-03-linux-shell/05-text-processing.md) (part 1 of 5)
- [ ] **Day 140** · 🔁 Review day (week 20): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 141** · [05: Text Processing ⭐](chapters/chapter-03-linux-shell/05-text-processing.md) (part 2 of 5)
- [ ] **Day 142** · [05: Text Processing ⭐](chapters/chapter-03-linux-shell/05-text-processing.md) (part 3 of 5)
- [ ] **Day 143** · [05: Text Processing ⭐](chapters/chapter-03-linux-shell/05-text-processing.md) (part 4 of 5)
- [ ] **Day 144** · [05: Text Processing ⭐](chapters/chapter-03-linux-shell/05-text-processing.md) (part 5 of 5)
- [ ] **Day 145** · [06: Pipes, Redirection & Exit Codes ⭐](chapters/chapter-03-linux-shell/06-pipes-and-redirection.md) (part 1 of 2)
- [ ] **Day 146** · [06: Pipes, Redirection & Exit Codes ⭐](chapters/chapter-03-linux-shell/06-pipes-and-redirection.md) (part 2 of 2)
- [ ] **Day 147** · 🔁 Review day (week 21): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 148** · [07: Permissions & Users](chapters/chapter-03-linux-shell/07-permissions-and-users.md) (part 1 of 2)
- [ ] **Day 149** · [07: Permissions & Users](chapters/chapter-03-linux-shell/07-permissions-and-users.md) (part 2 of 2)
- [ ] **Day 150** · [08: Processes, Jobs & Services](chapters/chapter-03-linux-shell/08-processes-and-jobs.md) (part 1 of 2)
- [ ] **Day 151** · [08: Processes, Jobs & Services](chapters/chapter-03-linux-shell/08-processes-and-jobs.md) (part 2 of 2)
- [ ] **Day 152** · [09: Environment Variables & Shell Configuration](chapters/chapter-03-linux-shell/09-environment-and-shell-config.md)
- [ ] **Day 153** · [10: Bash Scripting Basics ⭐](chapters/chapter-03-linux-shell/10-bash-scripting-basics.md) (part 1 of 4)
- [ ] **Day 154** · 🔁 Review day (week 22): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 155** · [10: Bash Scripting Basics ⭐](chapters/chapter-03-linux-shell/10-bash-scripting-basics.md) (part 2 of 4)
- [ ] **Day 156** · [10: Bash Scripting Basics ⭐](chapters/chapter-03-linux-shell/10-bash-scripting-basics.md) (part 3 of 4)
- [ ] **Day 157** · [10: Bash Scripting Basics ⭐](chapters/chapter-03-linux-shell/10-bash-scripting-basics.md) (part 4 of 4)
- [ ] **Day 158** · [11: Production-Grade Bash Scripts ⭐](chapters/chapter-03-linux-shell/11-bash-scripting-production.md) (part 1 of 4)
- [ ] **Day 159** · [11: Production-Grade Bash Scripts ⭐](chapters/chapter-03-linux-shell/11-bash-scripting-production.md) (part 2 of 4)
- [ ] **Day 160** · [11: Production-Grade Bash Scripts ⭐](chapters/chapter-03-linux-shell/11-bash-scripting-production.md) (part 3 of 4)
- [ ] **Day 161** · 🔁 Review day (week 23): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 162** · [11: Production-Grade Bash Scripts ⭐](chapters/chapter-03-linux-shell/11-bash-scripting-production.md) (part 4 of 4)
- [ ] **Day 163** · [12: Scheduling with cron](chapters/chapter-03-linux-shell/12-scheduling-with-cron.md)
- [ ] **Day 164** · [13: Networking & Remote Access](chapters/chapter-03-linux-shell/13-networking-and-remote.md) (part 1 of 2)
- [ ] **Day 165** · [13: Networking & Remote Access](chapters/chapter-03-linux-shell/13-networking-and-remote.md) (part 2 of 2)
- [ ] **Day 166** · [14: Archives, Compression & Disk Management](chapters/chapter-03-linux-shell/14-archives-compression-disk.md)
- [ ] **Day 167** · [15: Cloud & Data Engineering CLIs](chapters/chapter-03-linux-shell/15-cloud-and-data-cli.md) (part 1 of 3)
- [ ] **Day 168** · 🔁 Review day (week 24): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 169** · [15: Cloud & Data Engineering CLIs](chapters/chapter-03-linux-shell/15-cloud-and-data-cli.md) (part 2 of 3)
- [ ] **Day 170** · [15: Cloud & Data Engineering CLIs](chapters/chapter-03-linux-shell/15-cloud-and-data-cli.md) (part 3 of 3)
- [ ] **Day 171** · [16: Git: From Basics to Advanced ⭐](chapters/chapter-03-linux-shell/16-git-advanced.md) (part 1 of 4)
- [ ] **Day 172** · [16: Git: From Basics to Advanced ⭐](chapters/chapter-03-linux-shell/16-git-advanced.md) (part 2 of 4)
- [ ] **Day 173** · [16: Git: From Basics to Advanced ⭐](chapters/chapter-03-linux-shell/16-git-advanced.md) (part 3 of 4)
- [ ] **Day 174** · [16: Git: From Basics to Advanced ⭐](chapters/chapter-03-linux-shell/16-git-advanced.md) (part 4 of 4)
- [ ] **Day 175** · 🔁 Review day (week 25): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 176** · [17: Mini Project: A Production-Style File Ingestion Script ⭐](chapters/chapter-03-linux-shell/17-mini-project-shell-pipeline.md) (part 1 of 4)
- [ ] **Day 177** · [17: Mini Project: A Production-Style File Ingestion Script ⭐](chapters/chapter-03-linux-shell/17-mini-project-shell-pipeline.md) (part 2 of 4)
- [ ] **Day 178** · [17: Mini Project: A Production-Style File Ingestion Script ⭐](chapters/chapter-03-linux-shell/17-mini-project-shell-pipeline.md) (part 3 of 4)
- [ ] **Day 179** · [17: Mini Project: A Production-Style File Ingestion Script ⭐](chapters/chapter-03-linux-shell/17-mini-project-shell-pipeline.md) (part 4 of 4)
- [ ] **Day 180** · [18: Practice Exercises](chapters/chapter-03-linux-shell/18-exercises.md) (part 1 of 2)
- [ ] **Day 181** · [18: Practice Exercises](chapters/chapter-03-linux-shell/18-exercises.md) (part 2 of 2)
- [ ] **Day 182** · 🔁 Review day (week 26): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 183** · [19: Solutions](chapters/chapter-03-linux-shell/19-solutions.md) + [20: Linux, Shell & Git Interview Questions (with answers)](chapters/chapter-03-linux-shell/20-interview-questions.md) (part 1 of 2)
- [ ] **Day 184** · [20: Linux, Shell & Git Interview Questions (with answers)](chapters/chapter-03-linux-shell/20-interview-questions.md) (part 2 of 2) + [21: 3-Week Practice Plan & Completion Checklist](chapters/chapter-03-linux-shell/21-practice-plan-and-checklist.md)

### Chapter 4: Data Modeling & Warehousing

Days 185–231 · about 40 hours · [chapter README](chapters/chapter-04-data-modeling/README.md)

- [ ] **Day 185** · [01: Why Data Modeling?](chapters/chapter-04-data-modeling/01-why-data-modeling.md)
- [ ] **Day 186** · [02: ER Modeling & Normalization](chapters/chapter-04-data-modeling/02-er-modeling-and-normalization.md) (part 1 of 3)
- [ ] **Day 187** · [02: ER Modeling & Normalization](chapters/chapter-04-data-modeling/02-er-modeling-and-normalization.md) (part 2 of 3)
- [ ] **Day 188** · [02: ER Modeling & Normalization](chapters/chapter-04-data-modeling/02-er-modeling-and-normalization.md) (part 3 of 3)
- [ ] **Day 189** · 🔁 Review day (week 27): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 190** · [03: Data Warehouse, Data Lake, Lakehouse & Architectures](chapters/chapter-04-data-modeling/03-warehouse-lake-lakehouse.md) (part 1 of 2)
- [ ] **Day 191** · [03: Data Warehouse, Data Lake, Lakehouse & Architectures](chapters/chapter-04-data-modeling/03-warehouse-lake-lakehouse.md) (part 2 of 2)
- [ ] **Day 192** · [04: Dimensional Modeling Basics ⭐](chapters/chapter-04-data-modeling/04-dimensional-modeling-basics.md) (part 1 of 3)
- [ ] **Day 193** · [04: Dimensional Modeling Basics ⭐](chapters/chapter-04-data-modeling/04-dimensional-modeling-basics.md) (part 2 of 3)
- [ ] **Day 194** · [04: Dimensional Modeling Basics ⭐](chapters/chapter-04-data-modeling/04-dimensional-modeling-basics.md) (part 3 of 3)
- [ ] **Day 195** · [05: Fact Tables](chapters/chapter-04-data-modeling/05-fact-tables.md) (part 1 of 3)
- [ ] **Day 196** · 🔁 Review day (week 28): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 197** · [05: Fact Tables](chapters/chapter-04-data-modeling/05-fact-tables.md) (part 2 of 3)
- [ ] **Day 198** · [05: Fact Tables](chapters/chapter-04-data-modeling/05-fact-tables.md) (part 3 of 3)
- [ ] **Day 199** · [06: Dimension Tables](chapters/chapter-04-data-modeling/06-dimension-tables.md) (part 1 of 3)
- [ ] **Day 200** · [06: Dimension Tables](chapters/chapter-04-data-modeling/06-dimension-tables.md) (part 2 of 3)
- [ ] **Day 201** · [06: Dimension Tables](chapters/chapter-04-data-modeling/06-dimension-tables.md) (part 3 of 3)
- [ ] **Day 202** · [07: Slowly Changing Dimensions (SCD) ⭐](chapters/chapter-04-data-modeling/07-slowly-changing-dimensions.md) (part 1 of 4)
- [ ] **Day 203** · 🔁 Review day (week 29): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 204** · [07: Slowly Changing Dimensions (SCD) ⭐](chapters/chapter-04-data-modeling/07-slowly-changing-dimensions.md) (part 2 of 4)
- [ ] **Day 205** · [07: Slowly Changing Dimensions (SCD) ⭐](chapters/chapter-04-data-modeling/07-slowly-changing-dimensions.md) (part 3 of 4)
- [ ] **Day 206** · [07: Slowly Changing Dimensions (SCD) ⭐](chapters/chapter-04-data-modeling/07-slowly-changing-dimensions.md) (part 4 of 4)
- [ ] **Day 207** · [08: Advanced Dimensional Patterns](chapters/chapter-04-data-modeling/08-advanced-dimensional-patterns.md) (part 1 of 3)
- [ ] **Day 208** · [08: Advanced Dimensional Patterns](chapters/chapter-04-data-modeling/08-advanced-dimensional-patterns.md) (part 2 of 3)
- [ ] **Day 209** · [08: Advanced Dimensional Patterns](chapters/chapter-04-data-modeling/08-advanced-dimensional-patterns.md) (part 3 of 3)
- [ ] **Day 210** · 🔁 Review day (week 30): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 211** · [09: Data Vault 2.0](chapters/chapter-04-data-modeling/09-data-vault.md) (part 1 of 2)
- [ ] **Day 212** · [09: Data Vault 2.0](chapters/chapter-04-data-modeling/09-data-vault.md) (part 2 of 2)
- [ ] **Day 213** · [10: One Big Table (OBT) & the Modern Modeling Stack](chapters/chapter-04-data-modeling/10-obt-and-modern-modeling.md) (part 1 of 2)
- [ ] **Day 214** · [10: One Big Table (OBT) & the Modern Modeling Stack](chapters/chapter-04-data-modeling/10-obt-and-modern-modeling.md) (part 2 of 2)
- [ ] **Day 215** · [11: Modeling on the Lakehouse (Delta Lake / Databricks) ⭐](chapters/chapter-04-data-modeling/11-lakehouse-modeling.md) (part 1 of 3)
- [ ] **Day 216** · [11: Modeling on the Lakehouse (Delta Lake / Databricks) ⭐](chapters/chapter-04-data-modeling/11-lakehouse-modeling.md) (part 2 of 3)
- [ ] **Day 217** · 🔁 Review day (week 31): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 218** · [11: Modeling on the Lakehouse (Delta Lake / Databricks) ⭐](chapters/chapter-04-data-modeling/11-lakehouse-modeling.md) (part 3 of 3)
- [ ] **Day 219** · [12: NoSQL, Time-Series & Graph Modeling](chapters/chapter-04-data-modeling/12-nosql-and-other-models.md)
- [ ] **Day 220** · [13: Modeling for Performance & Cost](chapters/chapter-04-data-modeling/13-modeling-for-performance.md) (part 1 of 2)
- [ ] **Day 221** · [13: Modeling for Performance & Cost](chapters/chapter-04-data-modeling/13-modeling-for-performance.md) (part 2 of 2)
- [ ] **Day 222** · [14: Naming, Documentation, Model Tests & Data Contracts](chapters/chapter-04-data-modeling/14-naming-documentation-contracts.md)
- [ ] **Day 223** · [15: Case Study: Building an E-commerce Warehouse ⭐](chapters/chapter-04-data-modeling/15-case-study-ecommerce-warehouse.md) (part 1 of 2)
- [ ] **Day 224** · 🔁 Review day (week 32): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 225** · [15: Case Study: Building an E-commerce Warehouse ⭐](chapters/chapter-04-data-modeling/15-case-study-ecommerce-warehouse.md) (part 2 of 2) + [16: Design Case Studies (Interview Walkthroughs)](chapters/chapter-04-data-modeling/16-design-case-studies.md) (part 1 of 2)
- [ ] **Day 226** · [16: Design Case Studies (Interview Walkthroughs)](chapters/chapter-04-data-modeling/16-design-case-studies.md) (part 2 of 2)
- [ ] **Day 227** · [17: Practice Exercises](chapters/chapter-04-data-modeling/17-exercises.md) (part 1 of 2)
- [ ] **Day 228** · [17: Practice Exercises](chapters/chapter-04-data-modeling/17-exercises.md) (part 2 of 2)
- [ ] **Day 229** · [18: Solutions](chapters/chapter-04-data-modeling/18-solutions.md) + [19: Interview Questions: Data Modeling & Warehousing](chapters/chapter-04-data-modeling/19-interview-questions.md) (part 1 of 2)
- [ ] **Day 230** · [19: Interview Questions: Data Modeling & Warehousing](chapters/chapter-04-data-modeling/19-interview-questions.md) (part 2 of 2) + [20: 3-Week Practice Plan & Completion Checklist](chapters/chapter-04-data-modeling/20-practice-plan-and-checklist.md)
- [ ] **Day 231** · 🔁 Review day (week 33): re-read the week's notes, redo one hard example, catch up

## Part B: Phase 1: Big data, Databricks, Delta

*Ends with Project 1*

### Chapter 5: Big Data Evolution, Hadoop & Hive

Days 232–268 · about 32 hours · [chapter README](chapters/chapter-05-big-data-hadoop-hive/README.md)

- [ ] **Day 232** · [01: What Is Big Data?](chapters/chapter-05-big-data-hadoop-hive/01-what-is-big-data.md)
- [ ] **Day 233** · [02: Scaling Up vs Scaling Out](chapters/chapter-05-big-data-hadoop-hive/02-scaling-up-vs-out.md)
- [ ] **Day 234** · [03: Distributed Computing and the CAP Theorem ⭐](chapters/chapter-05-big-data-hadoop-hive/03-distributed-computing-and-cap.md) (part 1 of 2)
- [ ] **Day 235** · [03: Distributed Computing and the CAP Theorem ⭐](chapters/chapter-05-big-data-hadoop-hive/03-distributed-computing-and-cap.md) (part 2 of 2)
- [ ] **Day 236** · [04: From RDBMS to Lakehouse: A Short History](chapters/chapter-05-big-data-hadoop-hive/04-history-rdbms-to-lakehouse.md)
- [ ] **Day 237** · [05: HDFS, the Hadoop Distributed File System ⭐](chapters/chapter-05-big-data-hadoop-hive/05-hdfs.md) (part 1 of 3)
- [ ] **Day 238** · 🔁 Review day (week 34): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 239** · [05: HDFS, the Hadoop Distributed File System ⭐](chapters/chapter-05-big-data-hadoop-hive/05-hdfs.md) (part 2 of 3)
- [ ] **Day 240** · [05: HDFS, the Hadoop Distributed File System ⭐](chapters/chapter-05-big-data-hadoop-hive/05-hdfs.md) (part 3 of 3)
- [ ] **Day 241** · [06: MapReduce ⭐](chapters/chapter-05-big-data-hadoop-hive/06-mapreduce.md) (part 1 of 3)
- [ ] **Day 242** · [06: MapReduce ⭐](chapters/chapter-05-big-data-hadoop-hive/06-mapreduce.md) (part 2 of 3)
- [ ] **Day 243** · [06: MapReduce ⭐](chapters/chapter-05-big-data-hadoop-hive/06-mapreduce.md) (part 3 of 3)
- [ ] **Day 244** · [07: YARN, the cluster's resource manager ⭐](chapters/chapter-05-big-data-hadoop-hive/07-yarn.md) (part 1 of 2)
- [ ] **Day 245** · 🔁 Review day (week 35): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 246** · [07: YARN, the cluster's resource manager ⭐](chapters/chapter-05-big-data-hadoop-hive/07-yarn.md) (part 2 of 2) + [08: Why Spark replaced MapReduce ⭐](chapters/chapter-05-big-data-hadoop-hive/08-why-spark-replaced-mapreduce.md) (part 1 of 2)
- [ ] **Day 247** · [08: Why Spark replaced MapReduce ⭐](chapters/chapter-05-big-data-hadoop-hive/08-why-spark-replaced-mapreduce.md) (part 2 of 2)
- [ ] **Day 248** · [09: Hive architecture and the Metastore ⭐](chapters/chapter-05-big-data-hadoop-hive/09-hive-architecture-and-metastore.md) (part 1 of 2)
- [ ] **Day 249** · [09: Hive architecture and the Metastore ⭐](chapters/chapter-05-big-data-hadoop-hive/09-hive-architecture-and-metastore.md) (part 2 of 2)
- [ ] **Day 250** · [10: HiveQL basics ⭐](chapters/chapter-05-big-data-hadoop-hive/10-hiveql-basics.md) (part 1 of 2)
- [ ] **Day 251** · [10: HiveQL basics ⭐](chapters/chapter-05-big-data-hadoop-hive/10-hiveql-basics.md) (part 2 of 2)
- [ ] **Day 252** · 🔁 Review day (week 36): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 253** · [11: Managed vs external tables ⭐](chapters/chapter-05-big-data-hadoop-hive/11-managed-vs-external-tables.md) (part 1 of 2)
- [ ] **Day 254** · [11: Managed vs external tables ⭐](chapters/chapter-05-big-data-hadoop-hive/11-managed-vs-external-tables.md) (part 2 of 2) + [12: Partitioning and bucketing ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/12-partitioning-and-bucketing.md) (part 1 of 4)
- [ ] **Day 255** · [12: Partitioning and bucketing ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/12-partitioning-and-bucketing.md) (part 2 of 4)
- [ ] **Day 256** · [12: Partitioning and bucketing ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/12-partitioning-and-bucketing.md) (part 3 of 4)
- [ ] **Day 257** · [12: Partitioning and bucketing ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/12-partitioning-and-bucketing.md) (part 4 of 4) + [13: Hive file formats ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/13-hive-file-formats.md) (part 1 of 3)
- [ ] **Day 258** · [13: Hive file formats ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/13-hive-file-formats.md) (part 2 of 3)
- [ ] **Day 259** · 🔁 Review day (week 37): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 260** · [13: Hive file formats ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/13-hive-file-formats.md) (part 3 of 3) + [14: Mini project: a week of FoodRun orders, from CSV files to Hive tables ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/14-mini-project-foodrun-orders.md) (part 1 of 4)
- [ ] **Day 261** · [14: Mini project: a week of FoodRun orders, from CSV files to Hive tables ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/14-mini-project-foodrun-orders.md) (part 2 of 4)
- [ ] **Day 262** · [14: Mini project: a week of FoodRun orders, from CSV files to Hive tables ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/14-mini-project-foodrun-orders.md) (part 3 of 4)
- [ ] **Day 263** · [14: Mini project: a week of FoodRun orders, from CSV files to Hive tables ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/14-mini-project-foodrun-orders.md) (part 4 of 4) + [15: Practice Exercises](chapters/chapter-05-big-data-hadoop-hive/15-exercises.md) (part 1 of 3)
- [ ] **Day 264** · [15: Practice Exercises](chapters/chapter-05-big-data-hadoop-hive/15-exercises.md) (part 2 of 3)
- [ ] **Day 265** · [15: Practice Exercises](chapters/chapter-05-big-data-hadoop-hive/15-exercises.md) (part 3 of 3) + [16: Solutions](chapters/chapter-05-big-data-hadoop-hive/16-solutions.md)
- [ ] **Day 266** · 🔁 Review day (week 38): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 267** · [17: Interview Questions: Big Data, Hadoop & Hive](chapters/chapter-05-big-data-hadoop-hive/17-interview-questions.md)
- [ ] **Day 268** · [18: 2-Week Practice Plan & Completion Checklist](chapters/chapter-05-big-data-hadoop-hive/18-practice-plan-and-checklist.md)

### Chapter 6: Databricks Platform

Days 269–312 · about 38 hours · [chapter README](chapters/chapter-06-databricks-platform/README.md)

- [ ] **Day 269** · [01: What is Databricks?](chapters/chapter-06-databricks-platform/01-what-is-databricks.md)
- [ ] **Day 270** · [02: The workspace and notebooks](chapters/chapter-06-databricks-platform/02-workspace-and-notebooks.md) (part 1 of 2)
- [ ] **Day 271** · [02: The workspace and notebooks](chapters/chapter-06-databricks-platform/02-workspace-and-notebooks.md) (part 2 of 2) + [03: Clusters and compute ⭐](chapters/chapter-06-databricks-platform/03-clusters-and-compute.md) (part 1 of 3)
- [ ] **Day 272** · [03: Clusters and compute ⭐](chapters/chapter-06-databricks-platform/03-clusters-and-compute.md) (part 2 of 3)
- [ ] **Day 273** · 🔁 Review day (week 39): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 274** · [03: Clusters and compute ⭐](chapters/chapter-06-databricks-platform/03-clusters-and-compute.md) (part 3 of 3) + [04: DBFS, dbutils and volumes](chapters/chapter-06-databricks-platform/04-dbfs-dbutils-and-volumes.md) (part 1 of 2)
- [ ] **Day 275** · [04: DBFS, dbutils and volumes](chapters/chapter-06-databricks-platform/04-dbfs-dbutils-and-volumes.md) (part 2 of 2)
- [ ] **Day 276** · [05: Git folders](chapters/chapter-06-databricks-platform/05-git-folders.md)
- [ ] **Day 277** · [06: Reading files: CSV, JSON and Parquet](chapters/chapter-06-databricks-platform/06-reading-files.md) (part 1 of 2)
- [ ] **Day 278** · [06: Reading files: CSV, JSON and Parquet](chapters/chapter-06-databricks-platform/06-reading-files.md) (part 2 of 2)
- [ ] **Day 279** · [07: COPY INTO](chapters/chapter-06-databricks-platform/07-copy-into.md) (part 1 of 2)
- [ ] **Day 280** · 🔁 Review day (week 40): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 281** · [07: COPY INTO](chapters/chapter-06-databricks-platform/07-copy-into.md) (part 2 of 2) + [08: Auto Loader ⭐](chapters/chapter-06-databricks-platform/08-auto-loader.md) (part 1 of 3)
- [ ] **Day 282** · [08: Auto Loader ⭐](chapters/chapter-06-databricks-platform/08-auto-loader.md) (part 2 of 3)
- [ ] **Day 283** · [08: Auto Loader ⭐](chapters/chapter-06-databricks-platform/08-auto-loader.md) (part 3 of 3)
- [ ] **Day 284** · [09: JDBC sources](chapters/chapter-06-databricks-platform/09-jdbc-sources.md) (part 1 of 2)
- [ ] **Day 285** · [09: JDBC sources](chapters/chapter-06-databricks-platform/09-jdbc-sources.md) (part 2 of 2) + [10: Unity Catalog: the namespace and volumes ⭐](chapters/chapter-06-databricks-platform/10-unity-catalog-namespace-and-volumes.md) (part 1 of 3)
- [ ] **Day 286** · [10: Unity Catalog: the namespace and volumes ⭐](chapters/chapter-06-databricks-platform/10-unity-catalog-namespace-and-volumes.md) (part 2 of 3)
- [ ] **Day 287** · 🔁 Review day (week 41): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 288** · [10: Unity Catalog: the namespace and volumes ⭐](chapters/chapter-06-databricks-platform/10-unity-catalog-namespace-and-volumes.md) (part 3 of 3) + [11: Managed vs external tables and locations](chapters/chapter-06-databricks-platform/11-managed-vs-external-tables-and-locations.md) (part 1 of 2)
- [ ] **Day 289** · [11: Managed vs external tables and locations](chapters/chapter-06-databricks-platform/11-managed-vs-external-tables-and-locations.md) (part 2 of 2)
- [ ] **Day 290** · [12: Permissions, row filters, masks and lineage](chapters/chapter-06-databricks-platform/12-permissions-row-filters-masks-lineage.md) (part 1 of 2)
- [ ] **Day 291** · [12: Permissions, row filters, masks and lineage](chapters/chapter-06-databricks-platform/12-permissions-row-filters-masks-lineage.md) (part 2 of 2)
- [ ] **Day 292** · [13: Cloud integration and secrets](chapters/chapter-06-databricks-platform/13-cloud-integration-and-secrets.md) (part 1 of 2)
- [ ] **Day 293** · [13: Cloud integration and secrets](chapters/chapter-06-databricks-platform/13-cloud-integration-and-secrets.md) (part 2 of 2) + [14: Jobs and workflows ⭐](chapters/chapter-06-databricks-platform/14-jobs-and-workflows.md) (part 1 of 3)
- [ ] **Day 294** · 🔁 Review day (week 42): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 295** · [14: Jobs and workflows ⭐](chapters/chapter-06-databricks-platform/14-jobs-and-workflows.md) (part 2 of 3)
- [ ] **Day 296** · [14: Jobs and workflows ⭐](chapters/chapter-06-databricks-platform/14-jobs-and-workflows.md) (part 3 of 3)
- [ ] **Day 297** · [15: Lakeflow Declarative Pipelines ⭐](chapters/chapter-06-databricks-platform/15-lakeflow-declarative-pipelines.md) (part 1 of 3)
- [ ] **Day 298** · [15: Lakeflow Declarative Pipelines ⭐](chapters/chapter-06-databricks-platform/15-lakeflow-declarative-pipelines.md) (part 2 of 3)
- [ ] **Day 299** · [15: Lakeflow Declarative Pipelines ⭐](chapters/chapter-06-databricks-platform/15-lakeflow-declarative-pipelines.md) (part 3 of 3)
- [ ] **Day 300** · [16: Bundles, SQL warehouses and dashboards](chapters/chapter-06-databricks-platform/16-bundles-sql-warehouses-dashboards.md) (part 1 of 2)
- [ ] **Day 301** · 🔁 Review day (week 43): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 302** · [16: Bundles, SQL warehouses and dashboards](chapters/chapter-06-databricks-platform/16-bundles-sql-warehouses-dashboards.md) (part 2 of 2)
- [ ] **Day 303** · [17: Mini project: the FoodRun lakehouse, from JSON files to gold tables ⭐⭐](chapters/chapter-06-databricks-platform/17-mini-project-foodrun-lakehouse.md) (part 1 of 3)
- [ ] **Day 304** · [17: Mini project: the FoodRun lakehouse, from JSON files to gold tables ⭐⭐](chapters/chapter-06-databricks-platform/17-mini-project-foodrun-lakehouse.md) (part 2 of 3)
- [ ] **Day 305** · [17: Mini project: the FoodRun lakehouse, from JSON files to gold tables ⭐⭐](chapters/chapter-06-databricks-platform/17-mini-project-foodrun-lakehouse.md) (part 3 of 3)
- [ ] **Day 306** · [18: Practice Exercises](chapters/chapter-06-databricks-platform/18-exercises.md) (part 1 of 2)
- [ ] **Day 307** · [18: Practice Exercises](chapters/chapter-06-databricks-platform/18-exercises.md) (part 2 of 2)
- [ ] **Day 308** · 🔁 Review day (week 44): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 309** · [19: Solutions](chapters/chapter-06-databricks-platform/19-solutions.md) + [20: Interview Questions: Databricks Platform](chapters/chapter-06-databricks-platform/20-interview-questions.md) (part 1 of 2)
- [ ] **Day 310** · [20: Interview Questions: Databricks Platform](chapters/chapter-06-databricks-platform/20-interview-questions.md) (part 2 of 2) + [21: 2-Week Practice Plan & Completion Checklist](chapters/chapter-06-databricks-platform/21-practice-plan-and-checklist.md)
- [ ] **Day 311** · [22: What's New in 2026 (Databricks)](chapters/chapter-06-databricks-platform/22-whats-new-2026.md) + [23: Lakebase: Serverless Postgres Next to the Lakehouse](chapters/chapter-06-databricks-platform/23-lakebase-serverless-postgres.md) (part 1 of 2)
- [ ] **Day 312** · [23: Lakebase: Serverless Postgres Next to the Lakehouse](chapters/chapter-06-databricks-platform/23-lakebase-serverless-postgres.md) (part 2 of 2)

### Chapter 7: Lakehouse, Delta Lake & File Formats ⭐

Days 313–361 · about 42 hours · [chapter README](chapters/chapter-07-lakehouse-delta-lake/README.md)

- [ ] **Day 313** · [01: Row vs Columnar Storage ⭐](chapters/chapter-07-lakehouse-delta-lake/01-row-vs-columnar-storage.md) (part 1 of 2)
- [ ] **Day 314** · [01: Row vs Columnar Storage ⭐](chapters/chapter-07-lakehouse-delta-lake/01-row-vs-columnar-storage.md) (part 2 of 2) + [02: CSV, JSON, Avro, ORC, Parquet: When to Use Each](chapters/chapter-07-lakehouse-delta-lake/02-csv-json-avro-orc-parquet.md) (part 1 of 2)
- [ ] **Day 315** · 🔁 Review day (week 45): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 316** · [02: CSV, JSON, Avro, ORC, Parquet: When to Use Each](chapters/chapter-07-lakehouse-delta-lake/02-csv-json-avro-orc-parquet.md) (part 2 of 2)
- [ ] **Day 317** · [03: Inside a Parquet File ⭐](chapters/chapter-07-lakehouse-delta-lake/03-parquet-internals.md) (part 1 of 2)
- [ ] **Day 318** · [03: Inside a Parquet File ⭐](chapters/chapter-07-lakehouse-delta-lake/03-parquet-internals.md) (part 2 of 2)
- [ ] **Day 319** · [04: Compression: Snappy, LZ4, GZIP, ZSTD](chapters/chapter-07-lakehouse-delta-lake/04-compression.md)
- [ ] **Day 320** · [05: Why Table Formats Exist](chapters/chapter-07-lakehouse-delta-lake/05-why-table-formats.md)
- [ ] **Day 321** · [06: The Transaction Log and ACID ⭐⭐](chapters/chapter-07-lakehouse-delta-lake/06-transaction-log-and-acid.md) (part 1 of 3)
- [ ] **Day 322** · 🔁 Review day (week 46): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 323** · [06: The Transaction Log and ACID ⭐⭐](chapters/chapter-07-lakehouse-delta-lake/06-transaction-log-and-acid.md) (part 2 of 3)
- [ ] **Day 324** · [06: The Transaction Log and ACID ⭐⭐](chapters/chapter-07-lakehouse-delta-lake/06-transaction-log-and-acid.md) (part 3 of 3) + [07: Time Travel and RESTORE ⭐](chapters/chapter-07-lakehouse-delta-lake/07-time-travel-and-restore.md) (part 1 of 2)
- [ ] **Day 325** · [07: Time Travel and RESTORE ⭐](chapters/chapter-07-lakehouse-delta-lake/07-time-travel-and-restore.md) (part 2 of 2)
- [ ] **Day 326** · [08: UPDATE, DELETE and MERGE ⭐⭐](chapters/chapter-07-lakehouse-delta-lake/08-update-delete-merge.md) (part 1 of 3)
- [ ] **Day 327** · [08: UPDATE, DELETE and MERGE ⭐⭐](chapters/chapter-07-lakehouse-delta-lake/08-update-delete-merge.md) (part 2 of 3)
- [ ] **Day 328** · [08: UPDATE, DELETE and MERGE ⭐⭐](chapters/chapter-07-lakehouse-delta-lake/08-update-delete-merge.md) (part 3 of 3) + [09: Schema Enforcement and Schema Evolution ⭐](chapters/chapter-07-lakehouse-delta-lake/09-schema-enforcement-and-evolution.md) (part 1 of 3)
- [ ] **Day 329** · 🔁 Review day (week 47): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 330** · [09: Schema Enforcement and Schema Evolution ⭐](chapters/chapter-07-lakehouse-delta-lake/09-schema-enforcement-and-evolution.md) (part 2 of 3)
- [ ] **Day 331** · [09: Schema Enforcement and Schema Evolution ⭐](chapters/chapter-07-lakehouse-delta-lake/09-schema-enforcement-and-evolution.md) (part 3 of 3) + [10: OPTIMIZE, ZORDER and VACUUM ⭐](chapters/chapter-07-lakehouse-delta-lake/10-optimize-zorder-vacuum.md) (part 1 of 3)
- [ ] **Day 332** · [10: OPTIMIZE, ZORDER and VACUUM ⭐](chapters/chapter-07-lakehouse-delta-lake/10-optimize-zorder-vacuum.md) (part 2 of 3)
- [ ] **Day 333** · [10: OPTIMIZE, ZORDER and VACUUM ⭐](chapters/chapter-07-lakehouse-delta-lake/10-optimize-zorder-vacuum.md) (part 3 of 3) + [11: Liquid Clustering, Change Data Feed and Deletion Vectors ⭐](chapters/chapter-07-lakehouse-delta-lake/11-liquid-clustering-cdf-deletion-vectors.md) (part 1 of 3)
- [ ] **Day 334** · [11: Liquid Clustering, Change Data Feed and Deletion Vectors ⭐](chapters/chapter-07-lakehouse-delta-lake/11-liquid-clustering-cdf-deletion-vectors.md) (part 2 of 3)
- [ ] **Day 335** · [11: Liquid Clustering, Change Data Feed and Deletion Vectors ⭐](chapters/chapter-07-lakehouse-delta-lake/11-liquid-clustering-cdf-deletion-vectors.md) (part 3 of 3) + [12: Partitioning and the Small-File Problem ⭐ 🎓](chapters/chapter-07-lakehouse-delta-lake/12-partitioning-and-small-files.md) (part 1 of 3)
- [ ] **Day 336** · 🔁 Review day (week 48): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 337** · [12: Partitioning and the Small-File Problem ⭐ 🎓](chapters/chapter-07-lakehouse-delta-lake/12-partitioning-and-small-files.md) (part 2 of 3)
- [ ] **Day 338** · [12: Partitioning and the Small-File Problem ⭐ 🎓](chapters/chapter-07-lakehouse-delta-lake/12-partitioning-and-small-files.md) (part 3 of 3) + [13: Medallion Architecture: Bronze → Silver → Gold ⭐](chapters/chapter-07-lakehouse-delta-lake/13-medallion-architecture.md) (part 1 of 2)
- [ ] **Day 339** · [13: Medallion Architecture: Bronze → Silver → Gold ⭐](chapters/chapter-07-lakehouse-delta-lake/13-medallion-architecture.md) (part 2 of 2)
- [ ] **Day 340** · [14: Apache Iceberg, Apache Hudi, and Choosing a Table Format](chapters/chapter-07-lakehouse-delta-lake/14-iceberg-hudi-and-choosing-a-format.md) (part 1 of 2)
- [ ] **Day 341** · [14: Apache Iceberg, Apache Hudi, and Choosing a Table Format](chapters/chapter-07-lakehouse-delta-lake/14-iceberg-hudi-and-choosing-a-format.md) (part 2 of 2)
- [ ] **Day 342** · [15: Mini Project: An Incremental FoodRun Delta Lakehouse ⭐⭐](chapters/chapter-07-lakehouse-delta-lake/15-mini-project-foodrun-delta-lakehouse.md) (part 1 of 3)
- [ ] **Day 343** · 🔁 Review day (week 49): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 344** · [15: Mini Project: An Incremental FoodRun Delta Lakehouse ⭐⭐](chapters/chapter-07-lakehouse-delta-lake/15-mini-project-foodrun-delta-lakehouse.md) (part 2 of 3)
- [ ] **Day 345** · [15: Mini Project: An Incremental FoodRun Delta Lakehouse ⭐⭐](chapters/chapter-07-lakehouse-delta-lake/15-mini-project-foodrun-delta-lakehouse.md) (part 3 of 3)
- [ ] **Day 346** · [16: Practice Exercises](chapters/chapter-07-lakehouse-delta-lake/16-exercises.md) (part 1 of 2)
- [ ] **Day 347** · [16: Practice Exercises](chapters/chapter-07-lakehouse-delta-lake/16-exercises.md) (part 2 of 2)
- [ ] **Day 348** · [17: Solutions](chapters/chapter-07-lakehouse-delta-lake/17-solutions.md) + [18: Interview Questions: Lakehouse, Delta Lake & File Formats](chapters/chapter-07-lakehouse-delta-lake/18-interview-questions.md) (part 1 of 2)
- [ ] **Day 349** · [18: Interview Questions: Lakehouse, Delta Lake & File Formats](chapters/chapter-07-lakehouse-delta-lake/18-interview-questions.md) (part 2 of 2) + [19: 2-Week Practice Plan & Completion Checklist](chapters/chapter-07-lakehouse-delta-lake/19-practice-plan-and-checklist.md)
- [ ] **Day 350** · 🔁 Review day (week 50): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 351** · [20: Project 1 Guide: From Course Project to Portfolio Piece ⭐](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md) (part 1 of 8)
- [ ] **Day 352** · [20: Project 1 Guide: From Course Project to Portfolio Piece ⭐](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md) (part 2 of 8)
- [ ] **Day 353** · [20: Project 1 Guide: From Course Project to Portfolio Piece ⭐](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md) (part 3 of 8)
- [ ] **Day 354** · [20: Project 1 Guide: From Course Project to Portfolio Piece ⭐](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md) (part 4 of 8)
- [ ] **Day 355** · [20: Project 1 Guide: From Course Project to Portfolio Piece ⭐](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md) (part 5 of 8)
- [ ] **Day 356** · [20: Project 1 Guide: From Course Project to Portfolio Piece ⭐](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md) (part 6 of 8)
- [ ] **Day 357** · 🔁 Review day (week 51): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 358** · [20: Project 1 Guide: From Course Project to Portfolio Piece ⭐](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md) (part 7 of 8)
- [ ] **Day 359** · [20: Project 1 Guide: From Course Project to Portfolio Piece ⭐](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md) (part 8 of 8)
- [ ] **Day 360** · [21: Iceberg v3 Deep Dive: Deletion Vectors, Row Lineage, VARIANT](chapters/chapter-07-lakehouse-delta-lake/21-iceberg-v3-deep-dive.md) (part 1 of 2)
- [ ] **Day 361** · [21: Iceberg v3 Deep Dive: Deletion Vectors, Row Lineage, VARIANT](chapters/chapter-07-lakehouse-delta-lake/21-iceberg-v3-deep-dive.md) (part 2 of 2)

## Part C: Phase 2: Spark

*Ends with Project 2 and the resume checkpoint (roadmap Part D)*

### Chapter 8: Spark Architecture & Core

Days 362–387 · about 23 hours · [chapter README](chapters/chapter-08-spark-architecture-core/README.md)

- [ ] **Day 362** · [01: Why Spark?](chapters/chapter-08-spark-architecture-core/01-why-spark.md) + [02: Spark Architecture: Driver, Executors, Cluster Manager ⭐](chapters/chapter-08-spark-architecture-core/02-architecture-driver-executors-cluster-manager.md) (part 1 of 2)
- [ ] **Day 363** · [02: Spark Architecture: Driver, Executors, Cluster Manager ⭐](chapters/chapter-08-spark-architecture-core/02-architecture-driver-executors-cluster-manager.md) (part 2 of 2)
- [ ] **Day 364** · 🔁 Review day (week 52): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 365** · [03: SparkSession vs SparkContext](chapters/chapter-08-spark-architecture-core/03-sparksession-vs-sparkcontext.md) + [04: Lazy Evaluation, Transformations, Actions and the DAG ⭐](chapters/chapter-08-spark-architecture-core/04-lazy-evaluation-and-the-dag.md) (part 1 of 2)
- [ ] **Day 366** · [04: Lazy Evaluation, Transformations, Actions and the DAG ⭐](chapters/chapter-08-spark-architecture-core/04-lazy-evaluation-and-the-dag.md) (part 2 of 2)
- [ ] **Day 367** · [05: Jobs, Stages, Tasks, and Narrow vs Wide Transformations ⭐⭐](chapters/chapter-08-spark-architecture-core/05-jobs-stages-tasks-narrow-vs-wide.md) (part 1 of 3)
- [ ] **Day 368** · [05: Jobs, Stages, Tasks, and Narrow vs Wide Transformations ⭐⭐](chapters/chapter-08-spark-architecture-core/05-jobs-stages-tasks-narrow-vs-wide.md) (part 2 of 3)
- [ ] **Day 369** · [05: Jobs, Stages, Tasks, and Narrow vs Wide Transformations ⭐⭐](chapters/chapter-08-spark-architecture-core/05-jobs-stages-tasks-narrow-vs-wide.md) (part 3 of 3) + [06: The Catalyst Optimizer and the Tungsten Engine ⭐](chapters/chapter-08-spark-architecture-core/06-catalyst-and-tungsten.md) (part 1 of 3)
- [ ] **Day 370** · [06: The Catalyst Optimizer and the Tungsten Engine ⭐](chapters/chapter-08-spark-architecture-core/06-catalyst-and-tungsten.md) (part 2 of 3)
- [ ] **Day 371** · 🔁 Review day (week 53): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 372** · [06: The Catalyst Optimizer and the Tungsten Engine ⭐](chapters/chapter-08-spark-architecture-core/06-catalyst-and-tungsten.md) (part 3 of 3) + [07: Deployment Modes and spark-submit](chapters/chapter-08-spark-architecture-core/07-deployment-modes-and-spark-submit.md) (part 1 of 2)
- [ ] **Day 373** · [07: Deployment Modes and spark-submit](chapters/chapter-08-spark-architecture-core/07-deployment-modes-and-spark-submit.md) (part 2 of 2)
- [ ] **Day 374** · [08: RDDs, Partitions and Lineage](chapters/chapter-08-spark-architecture-core/08-rdds-and-partitions.md) (part 1 of 2)
- [ ] **Day 375** · [08: RDDs, Partitions and Lineage](chapters/chapter-08-spark-architecture-core/08-rdds-and-partitions.md) (part 2 of 2) + [09: RDD Transformations, and reduceByKey vs groupByKey ⭐](chapters/chapter-08-spark-architecture-core/09-rdd-transformations-reducebykey-vs-groupbykey.md) (part 1 of 2)
- [ ] **Day 376** · [09: RDD Transformations, and reduceByKey vs groupByKey ⭐](chapters/chapter-08-spark-architecture-core/09-rdd-transformations-reducebykey-vs-groupbykey.md) (part 2 of 2)
- [ ] **Day 377** · [10: Broadcast Variables and Accumulators](chapters/chapter-08-spark-architecture-core/10-broadcast-variables-and-accumulators.md)
- [ ] **Day 378** · 🔁 Review day (week 54): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 379** · [11: Why DataFrames Are Preferred Over RDDs ⭐](chapters/chapter-08-spark-architecture-core/11-why-dataframes-over-rdds.md)
- [ ] **Day 380** · [12: Mini Project: The FoodRun Daily Report, Launched with spark-submit ⭐⭐](chapters/chapter-08-spark-architecture-core/12-mini-project-foodrun-spark-submit.md) (part 1 of 3)
- [ ] **Day 381** · [12: Mini Project: The FoodRun Daily Report, Launched with spark-submit ⭐⭐](chapters/chapter-08-spark-architecture-core/12-mini-project-foodrun-spark-submit.md) (part 2 of 3)
- [ ] **Day 382** · [12: Mini Project: The FoodRun Daily Report, Launched with spark-submit ⭐⭐](chapters/chapter-08-spark-architecture-core/12-mini-project-foodrun-spark-submit.md) (part 3 of 3)
- [ ] **Day 383** · [13: Practice Exercises](chapters/chapter-08-spark-architecture-core/13-exercises.md) (part 1 of 2)
- [ ] **Day 384** · [13: Practice Exercises](chapters/chapter-08-spark-architecture-core/13-exercises.md) (part 2 of 2)
- [ ] **Day 385** · 🔁 Review day (week 55): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 386** · [14: Solutions](chapters/chapter-08-spark-architecture-core/14-solutions.md) + [15: Interview Questions: Spark Architecture & Core](chapters/chapter-08-spark-architecture-core/15-interview-questions.md) (part 1 of 2)
- [ ] **Day 387** · [15: Interview Questions: Spark Architecture & Core](chapters/chapter-08-spark-architecture-core/15-interview-questions.md) (part 2 of 2) + [16: 1-Week Practice Plan & Completion Checklist](chapters/chapter-08-spark-architecture-core/16-practice-plan-and-checklist.md)

### Chapter 9: Spark DataFrames & Spark SQL

Days 388–416 · about 25 hours · [chapter README](chapters/chapter-09-spark-dataframes-sql/README.md)

- [ ] **Day 388** · [01: Creating DataFrames and Defining Schemas](chapters/chapter-09-spark-dataframes-sql/01-creating-dataframes-and-schemas.md)
- [ ] **Day 389** · [02: select, withColumn, filter, drop, alias](chapters/chapter-09-spark-dataframes-sql/02-select-withcolumn-filter.md)
- [ ] **Day 390** · [03: groupBy, agg, orderBy and pivot](chapters/chapter-09-spark-dataframes-sql/03-groupby-agg-pivot.md) (part 1 of 2)
- [ ] **Day 391** · [03: groupBy, agg, orderBy and pivot](chapters/chapter-09-spark-dataframes-sql/03-groupby-agg-pivot.md) (part 2 of 2) + [04: Joins and Join Strategies ⭐⭐](chapters/chapter-09-spark-dataframes-sql/04-joins-and-join-strategies.md) (part 1 of 3)
- [ ] **Day 392** · 🔁 Review day (week 56): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 393** · [04: Joins and Join Strategies ⭐⭐](chapters/chapter-09-spark-dataframes-sql/04-joins-and-join-strategies.md) (part 2 of 3)
- [ ] **Day 394** · [04: Joins and Join Strategies ⭐⭐](chapters/chapter-09-spark-dataframes-sql/04-joins-and-join-strategies.md) (part 3 of 3)
- [ ] **Day 395** · [05: union and unionByName](chapters/chapter-09-spark-dataframes-sql/05-union-and-unionbyname.md) + [06: NULLs, Dates and Times](chapters/chapter-09-spark-dataframes-sql/06-nulls-dates-and-times.md) (part 1 of 2)
- [ ] **Day 396** · [06: NULLs, Dates and Times](chapters/chapter-09-spark-dataframes-sql/06-nulls-dates-and-times.md) (part 2 of 2)
- [ ] **Day 397** · [07: Window Functions in PySpark ⭐⭐](chapters/chapter-09-spark-dataframes-sql/07-window-functions.md) (part 1 of 2)
- [ ] **Day 398** · [07: Window Functions in PySpark ⭐⭐](chapters/chapter-09-spark-dataframes-sql/07-window-functions.md) (part 2 of 2)
- [ ] **Day 399** · 🔁 Review day (week 57): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 400** · [08: De-duplication ⭐](chapters/chapter-09-spark-dataframes-sql/08-deduplication.md)
- [ ] **Day 401** · [09: Spark SQL, Temp Views, and Mixing SQL with DataFrames](chapters/chapter-09-spark-dataframes-sql/09-spark-sql-temp-views.md)
- [ ] **Day 402** · [10: Reading and Writing: Options, Save Modes, partitionBy ⭐](chapters/chapter-09-spark-dataframes-sql/10-read-write-save-modes-partitioning.md) (part 1 of 2)
- [ ] **Day 403** · [10: Reading and Writing: Options, Save Modes, partitionBy ⭐](chapters/chapter-09-spark-dataframes-sql/10-read-write-save-modes-partitioning.md) (part 2 of 2) + [11: Dynamic Partition Overwrite and bucketBy](chapters/chapter-09-spark-dataframes-sql/11-dynamic-overwrite-and-bucketing.md) (part 1 of 2)
- [ ] **Day 404** · [11: Dynamic Partition Overwrite and bucketBy](chapters/chapter-09-spark-dataframes-sql/11-dynamic-overwrite-and-bucketing.md) (part 2 of 2) + [12: Reading Bad Records: PERMISSIVE, DROPMALFORMED, FAILFAST ⭐](chapters/chapter-09-spark-dataframes-sql/12-bad-records.md) (part 1 of 2)
- [ ] **Day 405** · [12: Reading Bad Records: PERMISSIVE, DROPMALFORMED, FAILFAST ⭐](chapters/chapter-09-spark-dataframes-sql/12-bad-records.md) (part 2 of 2) + [13: UDFs vs pandas UDFs vs Built-in Functions ⭐](chapters/chapter-09-spark-dataframes-sql/13-udfs-vs-pandas-udfs-vs-builtins.md) (part 1 of 2)
- [ ] **Day 406** · 🔁 Review day (week 58): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 407** · [13: UDFs vs pandas UDFs vs Built-in Functions ⭐](chapters/chapter-09-spark-dataframes-sql/13-udfs-vs-pandas-udfs-vs-builtins.md) (part 2 of 2) + [14: Testing PySpark Code](chapters/chapter-09-spark-dataframes-sql/14-testing-pyspark-code.md) (part 1 of 2)
- [ ] **Day 408** · [14: Testing PySpark Code](chapters/chapter-09-spark-dataframes-sql/14-testing-pyspark-code.md) (part 2 of 2) + [15: Mini Project: FoodRun Daily ETL with Tests ⭐⭐](chapters/chapter-09-spark-dataframes-sql/15-mini-project-foodrun-etl.md) (part 1 of 4)
- [ ] **Day 409** · [15: Mini Project: FoodRun Daily ETL with Tests ⭐⭐](chapters/chapter-09-spark-dataframes-sql/15-mini-project-foodrun-etl.md) (part 2 of 4)
- [ ] **Day 410** · [15: Mini Project: FoodRun Daily ETL with Tests ⭐⭐](chapters/chapter-09-spark-dataframes-sql/15-mini-project-foodrun-etl.md) (part 3 of 4)
- [ ] **Day 411** · [15: Mini Project: FoodRun Daily ETL with Tests ⭐⭐](chapters/chapter-09-spark-dataframes-sql/15-mini-project-foodrun-etl.md) (part 4 of 4) + [16: Exercises](chapters/chapter-09-spark-dataframes-sql/16-exercises.md) (part 1 of 3)
- [ ] **Day 412** · [16: Exercises](chapters/chapter-09-spark-dataframes-sql/16-exercises.md) (part 2 of 3)
- [ ] **Day 413** · 🔁 Review day (week 59): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 414** · [16: Exercises](chapters/chapter-09-spark-dataframes-sql/16-exercises.md) (part 3 of 3) + [17: Solutions](chapters/chapter-09-spark-dataframes-sql/17-solutions.md)
- [ ] **Day 415** · [18: Interview Questions](chapters/chapter-09-spark-dataframes-sql/18-interview-questions.md)
- [ ] **Day 416** · [19: Practice Plan and Checklist](chapters/chapter-09-spark-dataframes-sql/19-practice-plan-and-checklist.md)

### Chapter 10: Semi-Structured & Complex Data

Days 417–432 · about 14 hours · [chapter README](chapters/chapter-10-semi-structured-complex-data/README.md)

- [ ] **Day 417** · [01: Reading Nested and Multi-line JSON](chapters/chapter-10-semi-structured-complex-data/01-reading-nested-and-multiline-json.md) + [02: Schema Inference vs Explicit Schema (and Schema Drift)](chapters/chapter-10-semi-structured-complex-data/02-schema-inference-vs-explicit.md) (part 1 of 2)
- [ ] **Day 418** · [02: Schema Inference vs Explicit Schema (and Schema Drift)](chapters/chapter-10-semi-structured-complex-data/02-schema-inference-vs-explicit.md) (part 2 of 2) + [03: Reading XML](chapters/chapter-10-semi-structured-complex-data/03-reading-xml.md) (part 1 of 2)
- [ ] **Day 419** · [03: Reading XML](chapters/chapter-10-semi-structured-complex-data/03-reading-xml.md) (part 2 of 2) + [04: StructType, ArrayType, MapType](chapters/chapter-10-semi-structured-complex-data/04-struct-array-map.md) (part 1 of 2)
- [ ] **Day 420** · 🔁 Review day (week 60): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 421** · [04: StructType, ArrayType, MapType](chapters/chapter-10-semi-structured-complex-data/04-struct-array-map.md) (part 2 of 2) + [05: explode, explode_outer, posexplode, inline](chapters/chapter-10-semi-structured-complex-data/05-explode-family.md) (part 1 of 2)
- [ ] **Day 422** · [05: explode, explode_outer, posexplode, inline](chapters/chapter-10-semi-structured-complex-data/05-explode-family.md) (part 2 of 2) + [06: Flattening Deeply Nested JSON (a Generic flatten Function)](chapters/chapter-10-semi-structured-complex-data/06-flattening-nested-json.md) (part 1 of 2)
- [ ] **Day 423** · [06: Flattening Deeply Nested JSON (a Generic flatten Function)](chapters/chapter-10-semi-structured-complex-data/06-flattening-nested-json.md) (part 2 of 2) + [07: from_json, to_json, get_json_object, and the VARIANT Type](chapters/chapter-10-semi-structured-complex-data/07-json-functions-and-variant.md) (part 1 of 2)
- [ ] **Day 424** · [07: from_json, to_json, get_json_object, and the VARIANT Type](chapters/chapter-10-semi-structured-complex-data/07-json-functions-and-variant.md) (part 2 of 2) + [08: Higher-Order Functions: transform, filter, exists, aggregate](chapters/chapter-10-semi-structured-complex-data/08-higher-order-functions.md) (part 1 of 2)
- [ ] **Day 425** · [08: Higher-Order Functions: transform, filter, exists, aggregate](chapters/chapter-10-semi-structured-complex-data/08-higher-order-functions.md) (part 2 of 2) + [09: collect_list and collect_set](chapters/chapter-10-semi-structured-complex-data/09-collect-list-and-set.md)
- [ ] **Day 426** · [10: Mini Project: FoodRun Order Events → Silver Tables ⭐⭐](chapters/chapter-10-semi-structured-complex-data/10-mini-project-foodrun-events.md) (part 1 of 2)
- [ ] **Day 427** · 🔁 Review day (week 61): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 428** · [10: Mini Project: FoodRun Order Events → Silver Tables ⭐⭐](chapters/chapter-10-semi-structured-complex-data/10-mini-project-foodrun-events.md) (part 2 of 2)
- [ ] **Day 429** · [11: Exercises](chapters/chapter-10-semi-structured-complex-data/11-exercises.md) (part 1 of 2)
- [ ] **Day 430** · [11: Exercises](chapters/chapter-10-semi-structured-complex-data/11-exercises.md) (part 2 of 2)
- [ ] **Day 431** · [12: Solutions](chapters/chapter-10-semi-structured-complex-data/12-solutions.md) + [13: Interview Questions](chapters/chapter-10-semi-structured-complex-data/13-interview-questions.md) (part 1 of 2)
- [ ] **Day 432** · [13: Interview Questions](chapters/chapter-10-semi-structured-complex-data/13-interview-questions.md) (part 2 of 2) + [14: Practice Plan and Checklist](chapters/chapter-10-semi-structured-complex-data/14-practice-plan-and-checklist.md)

### Chapter 11: Spark Performance Tuning ⭐⭐

Days 433–451 · about 16 hours · [chapter README](chapters/chapter-11-spark-performance-tuning/README.md)

- [ ] **Day 433** · [01: Reading the Spark UI ⭐](chapters/chapter-11-spark-performance-tuning/01-spark-ui-tour.md)
- [ ] **Day 434** · 🔁 Review day (week 62): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 435** · [02: Reading Physical Plans (`explain()`)](chapters/chapter-11-spark-performance-tuning/02-reading-physical-plans.md)
- [ ] **Day 436** · [03: Partitioning: repartition, coalesce, shuffle partitions, partition size ⭐](chapters/chapter-11-spark-performance-tuning/03-partitioning.md)
- [ ] **Day 437** · [04: Join Tuning: BHJ vs SMJ vs SHJ, Threshold, Hints](chapters/chapter-11-spark-performance-tuning/04-join-tuning.md)
- [ ] **Day 438** · [05: Detecting Data Skew ⭐⭐](chapters/chapter-11-spark-performance-tuning/05-detecting-skew.md) + [06: Fixing Skew: Salting, AQE Skew Join, Broadcast ⭐⭐](chapters/chapter-11-spark-performance-tuning/06-fixing-skew-salting-aqe.md) (part 1 of 2)
- [ ] **Day 439** · [06: Fixing Skew: Salting, AQE Skew Join, Broadcast ⭐⭐](chapters/chapter-11-spark-performance-tuning/06-fixing-skew-salting-aqe.md) (part 2 of 2) + [07: Adaptive Query Execution (AQE) ⭐](chapters/chapter-11-spark-performance-tuning/07-adaptive-query-execution.md) (part 1 of 2)
- [ ] **Day 440** · [07: Adaptive Query Execution (AQE) ⭐](chapters/chapter-11-spark-performance-tuning/07-adaptive-query-execution.md) (part 2 of 2) + [08: Executor Memory, Cores, Overhead, and OOM Errors ⭐](chapters/chapter-11-spark-performance-tuning/08-executor-memory-and-oom.md) (part 1 of 2)
- [ ] **Day 441** · 🔁 Review day (week 63): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 442** · [08: Executor Memory, Cores, Overhead, and OOM Errors ⭐](chapters/chapter-11-spark-performance-tuning/08-executor-memory-and-oom.md) (part 2 of 2) + [09: cache vs persist, Storage Levels, and Spill](chapters/chapter-11-spark-performance-tuning/09-cache-persist-spill.md) (part 1 of 2)
- [ ] **Day 443** · [09: cache vs persist, Storage Levels, and Spill](chapters/chapter-11-spark-performance-tuning/09-cache-persist-spill.md) (part 2 of 2) + [10: Predicate Pushdown, Column Pruning, Partition Pruning, Dynamic Partition Pruning](chapters/chapter-11-spark-performance-tuning/10-pushdown-and-pruning.md) (part 1 of 2)
- [ ] **Day 444** · [10: Predicate Pushdown, Column Pruning, Partition Pruning, Dynamic Partition Pruning](chapters/chapter-11-spark-performance-tuning/10-pushdown-and-pruning.md) (part 2 of 2) + [11: Other Optimizations: collect/count Misuse, UDFs, Photon, Small Files, Config Checklist](chapters/chapter-11-spark-performance-tuning/11-other-optimizations.md)
- [ ] **Day 445** · [12: Mini Project: Tune a Slow FoodRun Report (Before/After Numbers) ⭐⭐](chapters/chapter-11-spark-performance-tuning/12-mini-project-slow-to-fast.md) (part 1 of 2)
- [ ] **Day 446** · [12: Mini Project: Tune a Slow FoodRun Report (Before/After Numbers) ⭐⭐](chapters/chapter-11-spark-performance-tuning/12-mini-project-slow-to-fast.md) (part 2 of 2)
- [ ] **Day 447** · [13: Exercises](chapters/chapter-11-spark-performance-tuning/13-exercises.md) (part 1 of 2)
- [ ] **Day 448** · 🔁 Review day (week 64): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 449** · [13: Exercises](chapters/chapter-11-spark-performance-tuning/13-exercises.md) (part 2 of 2)
- [ ] **Day 450** · [14: Solutions](chapters/chapter-11-spark-performance-tuning/14-solutions.md) + [15: Interview Questions](chapters/chapter-11-spark-performance-tuning/15-interview-questions.md) (part 1 of 2)
- [ ] **Day 451** · [15: Interview Questions](chapters/chapter-11-spark-performance-tuning/15-interview-questions.md) (part 2 of 2) + [16: Practice Plan and Checklist](chapters/chapter-11-spark-performance-tuning/16-practice-plan-and-checklist.md)

### Chapter 12: Spark on Cloud, APIs & Integrations

Days 452–470 · about 16 hours · [chapter README](chapters/chapter-12-spark-cloud-apis-integrations/README.md)

- [ ] **Day 452** · [01: Spark on Cloud Platforms: Databricks, EMR, Dataproc, Synapse, HDInsight, Fabric](chapters/chapter-12-spark-cloud-apis-integrations/01-spark-on-cloud-platforms.md) + [02: Cluster Sizing and Cost](chapters/chapter-12-spark-cloud-apis-integrations/02-cluster-sizing-and-cost.md) (part 1 of 2)
- [ ] **Day 453** · [02: Cluster Sizing and Cost](chapters/chapter-12-spark-cloud-apis-integrations/02-cluster-sizing-and-cost.md) (part 2 of 2) + [03: spark-submit and Its Parameters](chapters/chapter-12-spark-cloud-apis-integrations/03-spark-submit.md) (part 1 of 2)
- [ ] **Day 454** · [03: spark-submit and Its Parameters](chapters/chapter-12-spark-cloud-apis-integrations/03-spark-submit.md) (part 2 of 2) + [04: Cloud Orchestration: Databricks Workflows, ADF, Step Functions & Glue, Composer](chapters/chapter-12-spark-cloud-apis-integrations/04-cloud-orchestration.md) (part 1 of 2)
- [ ] **Day 455** · 🔁 Review day (week 65): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 456** · [04: Cloud Orchestration: Databricks Workflows, ADF, Step Functions & Glue, Composer](chapters/chapter-12-spark-cloud-apis-integrations/04-cloud-orchestration.md) (part 2 of 2) + [05: Reading REST APIs: Pagination, Auth, Rate Limits, Retries](chapters/chapter-12-spark-cloud-apis-integrations/05-reading-rest-apis.md) (part 1 of 2)
- [ ] **Day 457** · [05: Reading REST APIs: Pagination, Auth, Rate Limits, Retries](chapters/chapter-12-spark-cloud-apis-integrations/05-reading-rest-apis.md) (part 2 of 2) + [06: Converting API JSON into DataFrames (and Fetching in Parallel)](chapters/chapter-12-spark-cloud-apis-integrations/06-api-json-to-dataframes.md)
- [ ] **Day 458** · [07: Incremental API Loads: Watermark, Overlap Window, Idempotent MERGE](chapters/chapter-12-spark-cloud-apis-integrations/07-incremental-api-loads.md)
- [ ] **Day 459** · [08: JDBC: Parallel Reads with partitionColumn, Pushdown, Writes, Type Traps](chapters/chapter-12-spark-cloud-apis-integrations/08-jdbc-parallel-reads.md)
- [ ] **Day 460** · [09: Spark Connectors: Snowflake, Kafka, Cassandra, MongoDB (and Friends)](chapters/chapter-12-spark-cloud-apis-integrations/09-connectors-snowflake-kafka-cassandra-mongo.md) + [10: Writing to Cloud Storage and Warehouses](chapters/chapter-12-spark-cloud-apis-integrations/10-writing-to-cloud-storage-and-warehouses.md) (part 1 of 2)
- [ ] **Day 461** · [10: Writing to Cloud Storage and Warehouses](chapters/chapter-12-spark-cloud-apis-integrations/10-writing-to-cloud-storage-and-warehouses.md) (part 2 of 2) + [11: Mini Project: Partner API + Orders Database → Delta Lakehouse, Incrementally ⭐⭐](chapters/chapter-12-spark-cloud-apis-integrations/11-mini-project-api-and-jdbc-to-lakehouse.md) (part 1 of 3)
- [ ] **Day 462** · 🔁 Review day (week 66): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 463** · [11: Mini Project: Partner API + Orders Database → Delta Lakehouse, Incrementally ⭐⭐](chapters/chapter-12-spark-cloud-apis-integrations/11-mini-project-api-and-jdbc-to-lakehouse.md) (part 2 of 3)
- [ ] **Day 464** · [11: Mini Project: Partner API + Orders Database → Delta Lakehouse, Incrementally ⭐⭐](chapters/chapter-12-spark-cloud-apis-integrations/11-mini-project-api-and-jdbc-to-lakehouse.md) (part 3 of 3) + [12: Project 2: Make the Course Project Production-Grade](chapters/chapter-12-spark-cloud-apis-integrations/12-project-2-production-grade.md)
- [ ] **Day 465** · [13: Resume and Job-Readiness Checkpoint (Roadmap Part D)](chapters/chapter-12-spark-cloud-apis-integrations/13-resume-checkpoint.md) + [14: Exercises](chapters/chapter-12-spark-cloud-apis-integrations/14-exercises.md) (part 1 of 3)
- [ ] **Day 466** · [14: Exercises](chapters/chapter-12-spark-cloud-apis-integrations/14-exercises.md) (part 2 of 3)
- [ ] **Day 467** · [14: Exercises](chapters/chapter-12-spark-cloud-apis-integrations/14-exercises.md) (part 3 of 3) + [15: Solutions](chapters/chapter-12-spark-cloud-apis-integrations/15-solutions.md)
- [ ] **Day 468** · [16: Interview Questions](chapters/chapter-12-spark-cloud-apis-integrations/16-interview-questions.md)
- [ ] **Day 469** · 🔁 Review day (week 67): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 470** · [17: Practice Plan and Checklist](chapters/chapter-12-spark-cloud-apis-integrations/17-practice-plan-and-checklist.md)

## Part E: Advanced: streaming, orchestration, cloud, quality, AI

*Ch 15 is optional; in Ch 18 pick one cloud*

### Chapter 13: Kafka & Event Streaming

Days 471–488 · about 16 hours · [chapter README](chapters/chapter-13-kafka-event-streaming/README.md)

- [ ] **Day 471** · [01: Batch vs Streaming, and the Publish/Subscribe Model](chapters/chapter-13-kafka-event-streaming/01-batch-vs-streaming-and-pubsub.md) + [02: Brokers, Topics, Partitions, Offsets](chapters/chapter-13-kafka-event-streaming/02-brokers-topics-partitions-offsets.md) (part 1 of 2)
- [ ] **Day 472** · [02: Brokers, Topics, Partitions, Offsets](chapters/chapter-13-kafka-event-streaming/02-brokers-topics-partitions-offsets.md) (part 2 of 2) + [03: Producers, Consumers and Consumer Groups](chapters/chapter-13-kafka-event-streaming/03-producers-consumers-groups.md) (part 1 of 2)
- [ ] **Day 473** · [03: Producers, Consumers and Consumer Groups](chapters/chapter-13-kafka-event-streaming/03-producers-consumers-groups.md) (part 2 of 2) + [04: Replication, Leaders and Followers, ISR, acks](chapters/chapter-13-kafka-event-streaming/04-replication-leaders-isr.md) (part 1 of 2)
- [ ] **Day 474** · [04: Replication, Leaders and Followers, ISR, acks](chapters/chapter-13-kafka-event-streaming/04-replication-leaders-isr.md) (part 2 of 2) + [05: Retention and Log Compaction](chapters/chapter-13-kafka-event-streaming/05-retention-and-compaction.md) (part 1 of 2)
- [ ] **Day 475** · [05: Retention and Log Compaction](chapters/chapter-13-kafka-event-streaming/05-retention-and-compaction.md) (part 2 of 2) + [06: Delivery Semantics: At-most-once, At-least-once, Exactly-once ⭐⭐](chapters/chapter-13-kafka-event-streaming/06-delivery-semantics-exactly-once.md) (part 1 of 2)
- [ ] **Day 476** · 🔁 Review day (week 68): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 477** · [06: Delivery Semantics: At-most-once, At-least-once, Exactly-once ⭐⭐](chapters/chapter-13-kafka-event-streaming/06-delivery-semantics-exactly-once.md) (part 2 of 2)
- [ ] **Day 478** · [07: Partition Keys and Ordering Guarantees](chapters/chapter-13-kafka-event-streaming/07-partition-keys-and-ordering.md)
- [ ] **Day 479** · [08: Schema Registry, Avro and Protobuf](chapters/chapter-13-kafka-event-streaming/08-schema-registry-avro-protobuf.md)
- [ ] **Day 480** · [09: Kafka Connect: Source and Sink Connectors](chapters/chapter-13-kafka-event-streaming/09-kafka-connect.md) + [10: KRaft: Kafka Without ZooKeeper](chapters/chapter-13-kafka-event-streaming/10-kraft.md)
- [ ] **Day 481** · [11: Managed Alternatives: Amazon MSK, Kinesis, Azure Event Hubs, Google Pub/Sub, Confluent Cloud](chapters/chapter-13-kafka-event-streaming/11-managed-alternatives.md) + [12: Mini Project: FoodRun Order Events, Exactly-once in Effect ⭐⭐](chapters/chapter-13-kafka-event-streaming/12-mini-project-order-events.md) (part 1 of 3)
- [ ] **Day 482** · [12: Mini Project: FoodRun Order Events, Exactly-once in Effect ⭐⭐](chapters/chapter-13-kafka-event-streaming/12-mini-project-order-events.md) (part 2 of 3)
- [ ] **Day 483** · 🔁 Review day (week 69): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 484** · [12: Mini Project: FoodRun Order Events, Exactly-once in Effect ⭐⭐](chapters/chapter-13-kafka-event-streaming/12-mini-project-order-events.md) (part 3 of 3) + [13: Exercises](chapters/chapter-13-kafka-event-streaming/13-exercises.md) (part 1 of 3)
- [ ] **Day 485** · [13: Exercises](chapters/chapter-13-kafka-event-streaming/13-exercises.md) (part 2 of 3)
- [ ] **Day 486** · [13: Exercises](chapters/chapter-13-kafka-event-streaming/13-exercises.md) (part 3 of 3) + [14: Solutions](chapters/chapter-13-kafka-event-streaming/14-solutions.md)
- [ ] **Day 487** · [15: Interview Questions](chapters/chapter-13-kafka-event-streaming/15-interview-questions.md)
- [ ] **Day 488** · [16: Practice Plan and Checklist](chapters/chapter-13-kafka-event-streaming/16-practice-plan-and-checklist.md)

### Chapter 14: Spark Structured Streaming & CDC

Days 489–506 · about 16 hours · [chapter README](chapters/chapter-14-structured-streaming-cdc/README.md)

- [ ] **Day 489** · [01: The Micro-batch Model, `readStream` / `writeStream` ⭐](chapters/chapter-14-structured-streaming-cdc/01-micro-batch-model.md) + [02: Sources (Kafka, Files, Auto Loader) and Sinks (Delta, Kafka) ⭐](chapters/chapter-14-structured-streaming-cdc/02-sources-and-sinks.md) (part 1 of 2)
- [ ] **Day 490** · 🔁 Review day (week 70): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 491** · [02: Sources (Kafka, Files, Auto Loader) and Sinks (Delta, Kafka) ⭐](chapters/chapter-14-structured-streaming-cdc/02-sources-and-sinks.md) (part 2 of 2) + [03: Output Modes: Append, Update, Complete](chapters/chapter-14-structured-streaming-cdc/03-output-modes.md)
- [ ] **Day 492** · [04: Triggers: Default, processingTime, availableNow, once](chapters/chapter-14-structured-streaming-cdc/04-triggers.md) + [05: Checkpointing and Fault Tolerance ⭐⭐](chapters/chapter-14-structured-streaming-cdc/05-checkpointing-fault-tolerance.md) (part 1 of 2)
- [ ] **Day 493** · [05: Checkpointing and Fault Tolerance ⭐⭐](chapters/chapter-14-structured-streaming-cdc/05-checkpointing-fault-tolerance.md) (part 2 of 2) + [06: Watermarking and Late Data ⭐⭐](chapters/chapter-14-structured-streaming-cdc/06-watermarks-late-data.md) (part 1 of 2)
- [ ] **Day 494** · [06: Watermarking and Late Data ⭐⭐](chapters/chapter-14-structured-streaming-cdc/06-watermarks-late-data.md) (part 2 of 2) + [07: Windowed Aggregations: Tumbling, Sliding, Session](chapters/chapter-14-structured-streaming-cdc/07-windowed-aggregations.md)
- [ ] **Day 495** · [08: Stream-static and Stream-stream Joins](chapters/chapter-14-structured-streaming-cdc/08-stream-joins.md)
- [ ] **Day 496** · [09: `foreachBatch`: MERGE a Stream into Delta ⭐⭐](chapters/chapter-14-structured-streaming-cdc/09-foreachbatch-merge.md) + [10: What CDC Is: Query-based vs Log-based ⭐](chapters/chapter-14-structured-streaming-cdc/10-what-is-cdc.md)
- [ ] **Day 497** · 🔁 Review day (week 71): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 498** · [11: Debezium + Kafka](chapters/chapter-14-structured-streaming-cdc/11-debezium-kafka.md) + [12: Applying CDC to Delta (`MERGE`, `APPLY CHANGES` / `AUTO CDC`) ⭐⭐](chapters/chapter-14-structured-streaming-cdc/12-applying-cdc-to-delta.md) (part 1 of 2)
- [ ] **Day 499** · [12: Applying CDC to Delta (`MERGE`, `APPLY CHANGES` / `AUTO CDC`) ⭐⭐](chapters/chapter-14-structured-streaming-cdc/12-applying-cdc-to-delta.md) (part 2 of 2) + [13: Mini Project: FoodRun Real-time Revenue with CDC ⭐⭐](chapters/chapter-14-structured-streaming-cdc/13-mini-project-realtime-revenue.md) (part 1 of 3)
- [ ] **Day 500** · [13: Mini Project: FoodRun Real-time Revenue with CDC ⭐⭐](chapters/chapter-14-structured-streaming-cdc/13-mini-project-realtime-revenue.md) (part 2 of 3)
- [ ] **Day 501** · [13: Mini Project: FoodRun Real-time Revenue with CDC ⭐⭐](chapters/chapter-14-structured-streaming-cdc/13-mini-project-realtime-revenue.md) (part 3 of 3) + [14: Exercises](chapters/chapter-14-structured-streaming-cdc/14-exercises.md) (part 1 of 3)
- [ ] **Day 502** · [14: Exercises](chapters/chapter-14-structured-streaming-cdc/14-exercises.md) (part 2 of 3)
- [ ] **Day 503** · [14: Exercises](chapters/chapter-14-structured-streaming-cdc/14-exercises.md) (part 3 of 3) + [15: Solutions](chapters/chapter-14-structured-streaming-cdc/15-solutions.md) (part 1 of 2)
- [ ] **Day 504** · 🔁 Review day (week 72): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 505** · [15: Solutions](chapters/chapter-14-structured-streaming-cdc/15-solutions.md) (part 2 of 2) + [16: Interview Questions](chapters/chapter-14-structured-streaming-cdc/16-interview-questions.md) (part 1 of 2)
- [ ] **Day 506** · [16: Interview Questions](chapters/chapter-14-structured-streaming-cdc/16-interview-questions.md) (part 2 of 2) + [17: Practice Plan and Checklist](chapters/chapter-14-structured-streaming-cdc/17-practice-plan-and-checklist.md)

### Chapter 15: NoSQL (Cassandra, MongoDB, Redis)

Days 507–519 · about 11 hours · [chapter README](chapters/chapter-15-nosql-cassandra/README.md)

> Optional chapter: do it if your target jobs ask for Cassandra/NoSQL.

- [ ] **Day 507** · [01: SQL vs NoSQL, and the Four NoSQL Families](chapters/chapter-15-nosql-cassandra/01-sql-vs-nosql.md) + [02: Cassandra Architecture: Ring, Partition Key, Clustering Key ⭐](chapters/chapter-15-nosql-cassandra/02-cassandra-architecture.md) (part 1 of 2)
- [ ] **Day 508** · [02: Cassandra Architecture: Ring, Partition Key, Clustering Key ⭐](chapters/chapter-15-nosql-cassandra/02-cassandra-architecture.md) (part 2 of 2) + [03: Query-first Data Modeling ⭐⭐](chapters/chapter-15-nosql-cassandra/03-query-first-data-modeling.md) (part 1 of 2)
- [ ] **Day 509** · [03: Query-first Data Modeling ⭐⭐](chapters/chapter-15-nosql-cassandra/03-query-first-data-modeling.md) (part 2 of 2)
- [ ] **Day 510** · [04: Consistency Levels ⭐⭐](chapters/chapter-15-nosql-cassandra/04-consistency-levels.md)
- [ ] **Day 511** · 🔁 Review day (week 73): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 512** · [05: MongoDB and Redis Basics](chapters/chapter-15-nosql-cassandra/05-mongodb-redis-basics.md)
- [ ] **Day 513** · [06: Mini Project: FoodRun Order Tracking on Cassandra ⭐⭐](chapters/chapter-15-nosql-cassandra/06-mini-project-order-tracking.md) (part 1 of 2)
- [ ] **Day 514** · [06: Mini Project: FoodRun Order Tracking on Cassandra ⭐⭐](chapters/chapter-15-nosql-cassandra/06-mini-project-order-tracking.md) (part 2 of 2) + [07: Exercises](chapters/chapter-15-nosql-cassandra/07-exercises.md) (part 1 of 3)
- [ ] **Day 515** · [07: Exercises](chapters/chapter-15-nosql-cassandra/07-exercises.md) (part 2 of 3)
- [ ] **Day 516** · [07: Exercises](chapters/chapter-15-nosql-cassandra/07-exercises.md) (part 3 of 3) + [08: Solutions](chapters/chapter-15-nosql-cassandra/08-solutions.md)
- [ ] **Day 517** · [09: Interview Questions](chapters/chapter-15-nosql-cassandra/09-interview-questions.md)
- [ ] **Day 518** · 🔁 Review day (week 74): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 519** · [10: Practice Plan and Checklist](chapters/chapter-15-nosql-cassandra/10-practice-plan-and-checklist.md)

### Chapter 16: Orchestration with Airflow ⭐

Days 520–536 · about 16 hours · [chapter README](chapters/chapter-16-airflow-orchestration/README.md)

- [ ] **Day 520** · [01: Airflow Architecture ⭐](chapters/chapter-16-airflow-orchestration/01-airflow-architecture.md) + [02: DAGs, Tasks, Operators, Dependencies and Trigger Rules ⭐](chapters/chapter-16-airflow-orchestration/02-dags-tasks-operators.md) (part 1 of 2)
- [ ] **Day 521** · [02: DAGs, Tasks, Operators, Dependencies and Trigger Rules ⭐](chapters/chapter-16-airflow-orchestration/02-dags-tasks-operators.md) (part 2 of 2) + [03: Scheduling, `start_date`, `catchup`, Cron and Timetables ⭐⭐](chapters/chapter-16-airflow-orchestration/03-scheduling-catchup.md) (part 1 of 2)
- [ ] **Day 522** · [03: Scheduling, `start_date`, `catchup`, Cron and Timetables ⭐⭐](chapters/chapter-16-airflow-orchestration/03-scheduling-catchup.md) (part 2 of 2) + [04: XComs, Variables and Connections](chapters/chapter-16-airflow-orchestration/04-xcom-variables-connections.md) (part 1 of 2)
- [ ] **Day 523** · [04: XComs, Variables and Connections](chapters/chapter-16-airflow-orchestration/04-xcom-variables-connections.md) (part 2 of 2) + [05: Sensors and Deferrable Operators](chapters/chapter-16-airflow-orchestration/05-sensors-deferrable.md)
- [ ] **Day 524** · [06: The TaskFlow API (`@dag`, `@task`)](chapters/chapter-16-airflow-orchestration/06-taskflow-api.md) + [07: Dynamic Task Mapping](chapters/chapter-16-airflow-orchestration/07-dynamic-task-mapping.md)
- [ ] **Day 525** · 🔁 Review day (week 75): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 526** · [08: Retries, SLAs and Alerting](chapters/chapter-16-airflow-orchestration/08-retries-slas-alerting.md) + [09: Backfills and Idempotent Tasks ⭐⭐](chapters/chapter-16-airflow-orchestration/09-backfills-idempotency.md) (part 1 of 2)
- [ ] **Day 527** · [09: Backfills and Idempotent Tasks ⭐⭐](chapters/chapter-16-airflow-orchestration/09-backfills-idempotency.md) (part 2 of 2) + [10: Executors: Local, Celery, Kubernetes (and Concurrency Controls)](chapters/chapter-16-airflow-orchestration/10-executors.md) (part 1 of 2)
- [ ] **Day 528** · [10: Executors: Local, Celery, Kubernetes (and Concurrency Controls)](chapters/chapter-16-airflow-orchestration/10-executors.md) (part 2 of 2) + [11: Assets (Datasets): Data-aware Scheduling](chapters/chapter-16-airflow-orchestration/11-assets-data-aware-scheduling.md)
- [ ] **Day 529** · [12: Triggering Databricks, EMR, Glue and dbt from Airflow](chapters/chapter-16-airflow-orchestration/12-triggering-external-jobs.md) + [13: Managed Airflow: MWAA, Cloud Composer, Astronomer](chapters/chapter-16-airflow-orchestration/13-managed-airflow.md)
- [ ] **Day 530** · [14: Mini Project: Operating the FoodRun Daily Pipeline ⭐⭐](chapters/chapter-16-airflow-orchestration/14-mini-project-foodrun-daily.md) (part 1 of 2)
- [ ] **Day 531** · [14: Mini Project: Operating the FoodRun Daily Pipeline ⭐⭐](chapters/chapter-16-airflow-orchestration/14-mini-project-foodrun-daily.md) (part 2 of 2)
- [ ] **Day 532** · 🔁 Review day (week 76): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 533** · [15: Exercises](chapters/chapter-16-airflow-orchestration/15-exercises.md) (part 1 of 2)
- [ ] **Day 534** · [15: Exercises](chapters/chapter-16-airflow-orchestration/15-exercises.md) (part 2 of 2)
- [ ] **Day 535** · [16: Solutions](chapters/chapter-16-airflow-orchestration/16-solutions.md) + [17: Interview Questions](chapters/chapter-16-airflow-orchestration/17-interview-questions.md) (part 1 of 2)
- [ ] **Day 536** · [17: Interview Questions](chapters/chapter-16-airflow-orchestration/17-interview-questions.md) (part 2 of 2) + [18: Practice Plan and Checklist](chapters/chapter-16-airflow-orchestration/18-practice-plan-and-checklist.md)

### Chapter 17: Modern Data Stack, dbt & Cloud Warehouses ➕

Days 537–554 · about 15 hours · [chapter README](chapters/chapter-17-dbt-cloud-warehouses/README.md)

- [ ] **Day 537** · [01: Snowflake](chapters/chapter-17-dbt-cloud-warehouses/01-snowflake.md)
- [ ] **Day 538** · [02: BigQuery](chapters/chapter-17-dbt-cloud-warehouses/02-bigquery.md) + [03: Redshift, Synapse and Microsoft Fabric (overview)](chapters/chapter-17-dbt-cloud-warehouses/03-redshift-synapse-fabric.md) (part 1 of 2)
- [ ] **Day 539** · 🔁 Review day (week 77): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 540** · [03: Redshift, Synapse and Microsoft Fabric (overview)](chapters/chapter-17-dbt-cloud-warehouses/03-redshift-synapse-fabric.md) (part 2 of 2) + [04: dbt Models, Sources and ref()](chapters/chapter-17-dbt-cloud-warehouses/04-dbt-models-sources-ref.md) (part 1 of 2)
- [ ] **Day 541** · [04: dbt Models, Sources and ref()](chapters/chapter-17-dbt-cloud-warehouses/04-dbt-models-sources-ref.md) (part 2 of 2) + [05: Materializations: view, table, incremental, ephemeral](chapters/chapter-17-dbt-cloud-warehouses/05-materializations.md) (part 1 of 2)
- [ ] **Day 542** · [05: Materializations: view, table, incremental, ephemeral](chapters/chapter-17-dbt-cloud-warehouses/05-materializations.md) (part 2 of 2) + [06: Tests and Documentation](chapters/chapter-17-dbt-cloud-warehouses/06-tests-docs.md) (part 1 of 2)
- [ ] **Day 543** · [06: Tests and Documentation](chapters/chapter-17-dbt-cloud-warehouses/06-tests-docs.md) (part 2 of 2) + [07: Snapshots (SCD Type 2)](chapters/chapter-17-dbt-cloud-warehouses/07-snapshots.md)
- [ ] **Day 544** · [08: Jinja and Macros](chapters/chapter-17-dbt-cloud-warehouses/08-jinja-macros.md) + [09: dbt with Databricks and Snowflake, Environments and Slim CI](chapters/chapter-17-dbt-cloud-warehouses/09-dbt-databricks-snowflake-ci.md) (part 1 of 2)
- [ ] **Day 545** · [09: dbt with Databricks and Snowflake, Environments and Slim CI](chapters/chapter-17-dbt-cloud-warehouses/09-dbt-databricks-snowflake-ci.md) (part 2 of 2) + [10: Ingestion Tools: Fivetran, Airbyte, AWS Glue, Azure Data Factory](chapters/chapter-17-dbt-cloud-warehouses/10-ingestion-tools.md) (part 1 of 2)
- [ ] **Day 546** · 🔁 Review day (week 78): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 547** · [10: Ingestion Tools: Fivetran, Airbyte, AWS Glue, Azure Data Factory](chapters/chapter-17-dbt-cloud-warehouses/10-ingestion-tools.md) (part 2 of 2) + [11: Mini Project: FoodRun's dbt Warehouse, Verified](chapters/chapter-17-dbt-cloud-warehouses/11-mini-project-foodrun-warehouse.md) (part 1 of 3)
- [ ] **Day 548** · [11: Mini Project: FoodRun's dbt Warehouse, Verified](chapters/chapter-17-dbt-cloud-warehouses/11-mini-project-foodrun-warehouse.md) (part 2 of 3)
- [ ] **Day 549** · [11: Mini Project: FoodRun's dbt Warehouse, Verified](chapters/chapter-17-dbt-cloud-warehouses/11-mini-project-foodrun-warehouse.md) (part 3 of 3) + [16: What's New in 2026 (Snowflake and dbt)](chapters/chapter-17-dbt-cloud-warehouses/16-whats-new-2026.md)
- [ ] **Day 550** · [12: Exercises](chapters/chapter-17-dbt-cloud-warehouses/12-exercises.md) (part 1 of 2)
- [ ] **Day 551** · [12: Exercises](chapters/chapter-17-dbt-cloud-warehouses/12-exercises.md) (part 2 of 2)
- [ ] **Day 552** · [13: Solutions](chapters/chapter-17-dbt-cloud-warehouses/13-solutions.md) + [14: Interview Questions](chapters/chapter-17-dbt-cloud-warehouses/14-interview-questions.md) (part 1 of 2)
- [ ] **Day 553** · 🔁 Review day (week 79): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 554** · [14: Interview Questions](chapters/chapter-17-dbt-cloud-warehouses/14-interview-questions.md) (part 2 of 2) + [15: Practice Plan and Checklist](chapters/chapter-17-dbt-cloud-warehouses/15-practice-plan-and-checklist.md)

### Chapter 18: Cloud Platform, Pick ONE and Go Deep 🎓

Days 555–571 · about 16 hours · [chapter README](chapters/chapter-18-cloud-platforms/README.md)

> Pick ONE cloud (AWS, Azure or GCP) and do only its track lessons. The shared lessons are for everyone.

- [ ] **Day 555** · [01: Service Mapping and Choosing Your Cloud](chapters/chapter-18-cloud-platforms/01-service-mapping-and-choosing.md) + [02: AWS S3 for Data Lakes](chapters/chapter-18-cloud-platforms/02-aws-s3.md) (part 1 of 2) · *AWS track*
- [ ] **Day 556** · [02: AWS S3 for Data Lakes](chapters/chapter-18-cloud-platforms/02-aws-s3.md) (part 2 of 2) + [03: AWS IAM and EC2 Basics](chapters/chapter-18-cloud-platforms/03-aws-iam-ec2.md) (part 1 of 2) · *AWS track*
- [ ] **Day 557** · [03: AWS IAM and EC2 Basics](chapters/chapter-18-cloud-platforms/03-aws-iam-ec2.md) (part 2 of 2) + [04: AWS Processing: Glue, EMR, Athena, Redshift](chapters/chapter-18-cloud-platforms/04-aws-emr-glue-athena-redshift.md) (part 1 of 2) · *AWS track*
- [ ] **Day 558** · [04: AWS Processing: Glue, EMR, Athena, Redshift](chapters/chapter-18-cloud-platforms/04-aws-emr-glue-athena-redshift.md) (part 2 of 2) + [05: AWS Streaming and Serverless: Kinesis, MSK, Lambda, Bedrock](chapters/chapter-18-cloud-platforms/05-aws-kinesis-lambda-bedrock.md) · *AWS track*
- [ ] **Day 559** · [06: Azure Storage (ADLS Gen2) and Azure Databricks](chapters/chapter-18-cloud-platforms/06-azure-storage-databricks.md) · *Azure track*
- [ ] **Day 560** · 🔁 Review day (week 80): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 561** · [07: Azure Data Factory](chapters/chapter-18-cloud-platforms/07-azure-data-factory.md) · *Azure track*
- [ ] **Day 562** · [08: Azure Key Vault, Managed Identities, Event Hubs, Synapse/Fabric, AI Foundry](chapters/chapter-18-cloud-platforms/08-azure-security-streaming-fabric-ai.md) + [09: The GCP Track: GCS, Dataproc, Composer, Cloud SQL, BigQuery, Pub/Sub, Dataflow, Vertex AI](chapters/chapter-18-cloud-platforms/09-gcp-track.md) (part 1 of 2) · *Azure track* · *GCP track*
- [ ] **Day 563** · [09: The GCP Track: GCS, Dataproc, Composer, Cloud SQL, BigQuery, Pub/Sub, Dataflow, Vertex AI](chapters/chapter-18-cloud-platforms/09-gcp-track.md) (part 2 of 2) + [10: Cloud Concepts Common to All: Networking, IAM, Least Privilege](chapters/chapter-18-cloud-platforms/10-networking-and-security-common.md) · *GCP track*
- [ ] **Day 564** · [11: Cost Optimization](chapters/chapter-18-cloud-platforms/11-cost-optimization.md) + [12: Mini Project: FoodRun Landing-to-Curated on AWS, with an Azure Copy](chapters/chapter-18-cloud-platforms/12-mini-project-foodrun-landing.md) (part 1 of 3)
- [ ] **Day 565** · [12: Mini Project: FoodRun Landing-to-Curated on AWS, with an Azure Copy](chapters/chapter-18-cloud-platforms/12-mini-project-foodrun-landing.md) (part 2 of 3)
- [ ] **Day 566** · [12: Mini Project: FoodRun Landing-to-Curated on AWS, with an Azure Copy](chapters/chapter-18-cloud-platforms/12-mini-project-foodrun-landing.md) (part 3 of 3) + [17: What's New in 2026 (Microsoft Fabric)](chapters/chapter-18-cloud-platforms/17-whats-new-2026.md)
- [ ] **Day 567** · 🔁 Review day (week 81): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 568** · [13: Exercises](chapters/chapter-18-cloud-platforms/13-exercises.md) (part 1 of 2)
- [ ] **Day 569** · [13: Exercises](chapters/chapter-18-cloud-platforms/13-exercises.md) (part 2 of 2)
- [ ] **Day 570** · [14: Solutions](chapters/chapter-18-cloud-platforms/14-solutions.md) + [15: Interview Questions](chapters/chapter-18-cloud-platforms/15-interview-questions.md) (part 1 of 2)
- [ ] **Day 571** · [15: Interview Questions](chapters/chapter-18-cloud-platforms/15-interview-questions.md) (part 2 of 2) + [16: Practice Plan and Checklist](chapters/chapter-18-cloud-platforms/16-practice-plan-and-checklist.md)

### Chapter 19: DevOps for Data (CI/CD, Docker, Terraform) ➕

Days 572–588 · about 14 hours · [chapter README](chapters/chapter-19-devops-for-data/README.md)

- [ ] **Day 572** · [01: Docker, Images and Containers](chapters/chapter-19-devops-for-data/01-docker-images-containers.md)
- [ ] **Day 573** · [02: Docker Compose, Running a Local Stack](chapters/chapter-19-devops-for-data/02-docker-compose.md)
- [ ] **Day 574** · 🔁 Review day (week 82): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 575** · [03: Kubernetes for Data Engineers (Awareness Level)](chapters/chapter-19-devops-for-data/03-kubernetes-awareness.md) + [04: CI/CD with GitHub Actions and Azure DevOps](chapters/chapter-19-devops-for-data/04-ci-cd-github-actions-azure-devops.md) (part 1 of 2)
- [ ] **Day 576** · [04: CI/CD with GitHub Actions and Azure DevOps](chapters/chapter-19-devops-for-data/04-ci-cd-github-actions-azure-devops.md) (part 2 of 2)
- [ ] **Day 577** · [05: Databricks Asset Bundles](chapters/chapter-19-devops-for-data/05-databricks-asset-bundles.md) + [06: Terraform Basics: Providers, Resources, State](chapters/chapter-19-devops-for-data/06-terraform-basics.md) (part 1 of 2)
- [ ] **Day 578** · [06: Terraform Basics: Providers, Resources, State](chapters/chapter-19-devops-for-data/06-terraform-basics.md) (part 2 of 2)
- [ ] **Day 579** · [07: Terraform Modules and Environments](chapters/chapter-19-devops-for-data/07-terraform-modules-environments.md)
- [ ] **Day 580** · [08: Environment Strategy: dev → test → prod](chapters/chapter-19-devops-for-data/08-environment-strategy.md) + [09: Mini Project: FoodRun Release Pipeline](chapters/chapter-19-devops-for-data/09-mini-project-release-pipeline.md) (part 1 of 3)
- [ ] **Day 581** · 🔁 Review day (week 83): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 582** · [09: Mini Project: FoodRun Release Pipeline](chapters/chapter-19-devops-for-data/09-mini-project-release-pipeline.md) (part 2 of 3)
- [ ] **Day 583** · [09: Mini Project: FoodRun Release Pipeline](chapters/chapter-19-devops-for-data/09-mini-project-release-pipeline.md) (part 3 of 3) + [10: Exercises](chapters/chapter-19-devops-for-data/10-exercises.md) (part 1 of 3)
- [ ] **Day 584** · [10: Exercises](chapters/chapter-19-devops-for-data/10-exercises.md) (part 2 of 3)
- [ ] **Day 585** · [10: Exercises](chapters/chapter-19-devops-for-data/10-exercises.md) (part 3 of 3) + [11: Solutions](chapters/chapter-19-devops-for-data/11-solutions.md) (part 1 of 2)
- [ ] **Day 586** · [11: Solutions](chapters/chapter-19-devops-for-data/11-solutions.md) (part 2 of 2) + [12: Interview Questions](chapters/chapter-19-devops-for-data/12-interview-questions.md) (part 1 of 2)
- [ ] **Day 587** · [12: Interview Questions](chapters/chapter-19-devops-for-data/12-interview-questions.md) (part 2 of 2) + [13: Practice Plan and Checklist](chapters/chapter-19-devops-for-data/13-practice-plan-and-checklist.md)
- [ ] **Day 588** · 🔁 Review day (week 84): re-read the week's notes, redo one hard example, catch up

### Chapter 20: Data Quality, Governance & Observability ➕

Days 589–605 · about 15 hours · [chapter README](chapters/chapter-20-data-quality-governance-observability/README.md)

- [ ] **Day 589** · [01: Data Quality Dimensions](chapters/chapter-20-data-quality-governance-observability/01-data-quality-dimensions.md) + [02: Great Expectations](chapters/chapter-20-data-quality-governance-observability/02-great-expectations.md) (part 1 of 2)
- [ ] **Day 590** · [02: Great Expectations](chapters/chapter-20-data-quality-governance-observability/02-great-expectations.md) (part 2 of 2) + [03: Soda Checks (SodaCL)](chapters/chapter-20-data-quality-governance-observability/03-soda-checks.md) (part 1 of 2)
- [ ] **Day 591** · [03: Soda Checks (SodaCL)](chapters/chapter-20-data-quality-governance-observability/03-soda-checks.md) (part 2 of 2) + [04: dbt Tests, DLT Expectations and the Quarantine Pattern](chapters/chapter-20-data-quality-governance-observability/04-dbt-tests-dlt-expectations-quarantine.md) (part 1 of 2)
- [ ] **Day 592** · [04: dbt Tests, DLT Expectations and the Quarantine Pattern](chapters/chapter-20-data-quality-governance-observability/04-dbt-tests-dlt-expectations-quarantine.md) (part 2 of 2) + [05: Data Catalogs and Lineage](chapters/chapter-20-data-quality-governance-observability/05-catalogs-and-lineage.md) (part 1 of 2)
- [ ] **Day 593** · [05: Data Catalogs and Lineage](chapters/chapter-20-data-quality-governance-observability/05-catalogs-and-lineage.md) (part 2 of 2) + [06: PII Handling: Masking, Hashing, Tokenisation, Encryption](chapters/chapter-20-data-quality-governance-observability/06-pii-handling.md) (part 1 of 2)
- [ ] **Day 594** · [06: PII Handling: Masking, Hashing, Tokenisation, Encryption](chapters/chapter-20-data-quality-governance-observability/06-pii-handling.md) (part 2 of 2) + [07: GDPR, DPDP and the Right to Be Forgotten in a Lakehouse](chapters/chapter-20-data-quality-governance-observability/07-gdpr-dpdp-right-to-be-forgotten.md) (part 1 of 2)
- [ ] **Day 595** · 🔁 Review day (week 85): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 596** · [07: GDPR, DPDP and the Right to Be Forgotten in a Lakehouse](chapters/chapter-20-data-quality-governance-observability/07-gdpr-dpdp-right-to-be-forgotten.md) (part 2 of 2) + [08: Encryption at Rest and in Transit](chapters/chapter-20-data-quality-governance-observability/08-encryption-at-rest-in-transit.md)
- [ ] **Day 597** · [09: Pipeline Monitoring, Logging and Alerting](chapters/chapter-20-data-quality-governance-observability/09-pipeline-monitoring-logging-alerting.md) + [10: Freshness, Volume Anomalies, SLAs and SLOs for Data](chapters/chapter-20-data-quality-governance-observability/10-freshness-volume-anomalies-slas-slos.md) (part 1 of 2)
- [ ] **Day 598** · [10: Freshness, Volume Anomalies, SLAs and SLOs for Data](chapters/chapter-20-data-quality-governance-observability/10-freshness-volume-anomalies-slas-slos.md) (part 2 of 2) + [11: Mini Project: FoodRun Data Reliability](chapters/chapter-20-data-quality-governance-observability/11-mini-project-foodrun-data-reliability.md) (part 1 of 3)
- [ ] **Day 599** · [11: Mini Project: FoodRun Data Reliability](chapters/chapter-20-data-quality-governance-observability/11-mini-project-foodrun-data-reliability.md) (part 2 of 3)
- [ ] **Day 600** · [11: Mini Project: FoodRun Data Reliability](chapters/chapter-20-data-quality-governance-observability/11-mini-project-foodrun-data-reliability.md) (part 3 of 3) + [12: Exercises](chapters/chapter-20-data-quality-governance-observability/12-exercises.md) (part 1 of 3)
- [ ] **Day 601** · [12: Exercises](chapters/chapter-20-data-quality-governance-observability/12-exercises.md) (part 2 of 3)
- [ ] **Day 602** · 🔁 Review day (week 86): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 603** · [12: Exercises](chapters/chapter-20-data-quality-governance-observability/12-exercises.md) (part 3 of 3) + [13: Solutions](chapters/chapter-20-data-quality-governance-observability/13-solutions.md) (part 1 of 2)
- [ ] **Day 604** · [13: Solutions](chapters/chapter-20-data-quality-governance-observability/13-solutions.md) (part 2 of 2) + [14: Interview Questions](chapters/chapter-20-data-quality-governance-observability/14-interview-questions.md) (part 1 of 2)
- [ ] **Day 605** · [14: Interview Questions](chapters/chapter-20-data-quality-governance-observability/14-interview-questions.md) (part 2 of 2) + [15: Practice Plan and Checklist](chapters/chapter-20-data-quality-governance-observability/15-practice-plan-and-checklist.md)

### Chapter 21: AI for Data Engineers (LLM, RAG)

Days 606–621 · about 14 hours · [chapter README](chapters/chapter-21-ai-for-data-engineers/README.md)

- [ ] **Day 606** · [01: LLM Basics: Tokens, Prompts, Embeddings](chapters/chapter-21-ai-for-data-engineers/01-llm-basics-tokens-prompts-embeddings.md)
- [ ] **Day 607** · [02: RAG Architecture](chapters/chapter-21-ai-for-data-engineers/02-rag-architecture.md)
- [ ] **Day 608** · [03: Data Engineering for AI: Preparing Unstructured Data](chapters/chapter-21-ai-for-data-engineers/03-unstructured-data-prep.md)
- [ ] **Day 609** · 🔁 Review day (week 87): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 610** · [04: Chunking and Retrieval Evaluation](chapters/chapter-21-ai-for-data-engineers/04-chunking-and-retrieval-evaluation.md)
- [ ] **Day 611** · [05: Vector Databases: FAISS, pgvector, Pinecone, Databricks Vector Search](chapters/chapter-21-ai-for-data-engineers/05-vector-databases.md)
- [ ] **Day 612** · [06: Cloud AI Services: Bedrock, Azure AI Foundry, Vertex AI](chapters/chapter-21-ai-for-data-engineers/06-cloud-ai-services.md) + [07: Using AI Assistants for SQL and PySpark](chapters/chapter-21-ai-for-data-engineers/07-ai-assistants-for-sql-and-pyspark.md) (part 1 of 2)
- [ ] **Day 613** · [07: Using AI Assistants for SQL and PySpark](chapters/chapter-21-ai-for-data-engineers/07-ai-assistants-for-sql-and-pyspark.md) (part 2 of 2) + [08: Feature Stores and MLOps Awareness (MLflow) ➕](chapters/chapter-21-ai-for-data-engineers/08-feature-stores-and-mlops.md) (part 1 of 2)
- [ ] **Day 614** · [08: Feature Stores and MLOps Awareness (MLflow) ➕](chapters/chapter-21-ai-for-data-engineers/08-feature-stores-and-mlops.md) (part 2 of 2) + [09: Mini Project: FoodRun Support Assistant Knowledge Pipeline](chapters/chapter-21-ai-for-data-engineers/09-mini-project-support-assistant-pipeline.md) (part 1 of 3)
- [ ] **Day 615** · [09: Mini Project: FoodRun Support Assistant Knowledge Pipeline](chapters/chapter-21-ai-for-data-engineers/09-mini-project-support-assistant-pipeline.md) (part 2 of 3)
- [ ] **Day 616** · 🔁 Review day (week 88): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 617** · [09: Mini Project: FoodRun Support Assistant Knowledge Pipeline](chapters/chapter-21-ai-for-data-engineers/09-mini-project-support-assistant-pipeline.md) (part 3 of 3) + [10: Exercises](chapters/chapter-21-ai-for-data-engineers/10-exercises.md) (part 1 of 3)
- [ ] **Day 618** · [10: Exercises](chapters/chapter-21-ai-for-data-engineers/10-exercises.md) (part 2 of 3)
- [ ] **Day 619** · [10: Exercises](chapters/chapter-21-ai-for-data-engineers/10-exercises.md) (part 3 of 3) + [11: Solutions](chapters/chapter-21-ai-for-data-engineers/11-solutions.md)
- [ ] **Day 620** · [12: Interview Questions](chapters/chapter-21-ai-for-data-engineers/12-interview-questions.md)
- [ ] **Day 621** · [13: Practice Plan and Checklist](chapters/chapter-21-ai-for-data-engineers/13-practice-plan-and-checklist.md)

## Part F: Interview preparation

### Chapter 22: Data Engineering System Design ⭐

Days 622–638 · about 14 hours · [chapter README](chapters/chapter-22-system-design/README.md)

- [ ] **Day 622** · [01: A Framework for Data System Design Interviews](chapters/chapter-22-system-design/01-system-design-framework.md) + [02: Back-of-the-Envelope Capacity Estimation](chapters/chapter-22-system-design/02-capacity-estimation.md) (part 1 of 2)
- [ ] **Day 623** · 🔁 Review day (week 89): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 624** · [02: Back-of-the-Envelope Capacity Estimation](chapters/chapter-22-system-design/02-capacity-estimation.md) (part 2 of 2) + [03: Design: A Batch Pipeline for 1 Billion Events per Day](chapters/chapter-22-system-design/03-batch-pipeline-1-billion-events.md) (part 1 of 2)
- [ ] **Day 625** · [03: Design: A Batch Pipeline for 1 Billion Events per Day](chapters/chapter-22-system-design/03-batch-pipeline-1-billion-events.md) (part 2 of 2) + [04: Design: Real-Time Clickstream Analytics](chapters/chapter-22-system-design/04-realtime-clickstream-analytics.md) (part 1 of 2)
- [ ] **Day 626** · [04: Design: Real-Time Clickstream Analytics](chapters/chapter-22-system-design/04-realtime-clickstream-analytics.md) (part 2 of 2) + [05: Design: CDC from an OLTP Database into a Lakehouse](chapters/chapter-22-system-design/05-cdc-into-lakehouse.md) (part 1 of 2)
- [ ] **Day 627** · [05: Design: CDC from an OLTP Database into a Lakehouse](chapters/chapter-22-system-design/05-cdc-into-lakehouse.md) (part 2 of 2) + [06: Design: A Data Warehouse for an E-commerce Company](chapters/chapter-22-system-design/06-ecommerce-data-warehouse.md) (part 1 of 2)
- [ ] **Day 628** · [06: Design: A Data Warehouse for an E-commerce Company](chapters/chapter-22-system-design/06-ecommerce-data-warehouse.md) (part 2 of 2) + [07: Design: A Real-Time Fraud Detection Pipeline](chapters/chapter-22-system-design/07-realtime-fraud-detection.md) (part 1 of 2)
- [ ] **Day 629** · [07: Design: A Real-Time Fraud Detection Pipeline](chapters/chapter-22-system-design/07-realtime-fraud-detection.md) (part 2 of 2) + [08: Design: Migrating from On-Prem Hadoop to the Cloud](chapters/chapter-22-system-design/08-hadoop-to-cloud-migration.md) (part 1 of 2)
- [ ] **Day 630** · 🔁 Review day (week 90): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 631** · [08: Design: Migrating from On-Prem Hadoop to the Cloud](chapters/chapter-22-system-design/08-hadoop-to-cloud-migration.md) (part 2 of 2) + [09: Mini Project: Design FoodRun's Data Platform (a Full Mock Interview)](chapters/chapter-22-system-design/09-mini-project-foodrun-platform-design.md) (part 1 of 3)
- [ ] **Day 632** · [09: Mini Project: Design FoodRun's Data Platform (a Full Mock Interview)](chapters/chapter-22-system-design/09-mini-project-foodrun-platform-design.md) (part 2 of 3)
- [ ] **Day 633** · [09: Mini Project: Design FoodRun's Data Platform (a Full Mock Interview)](chapters/chapter-22-system-design/09-mini-project-foodrun-platform-design.md) (part 3 of 3) + [10: Exercises](chapters/chapter-22-system-design/10-exercises.md) (part 1 of 3)
- [ ] **Day 634** · [10: Exercises](chapters/chapter-22-system-design/10-exercises.md) (part 2 of 3)
- [ ] **Day 635** · [10: Exercises](chapters/chapter-22-system-design/10-exercises.md) (part 3 of 3) + [11: Solutions](chapters/chapter-22-system-design/11-solutions.md)
- [ ] **Day 636** · [12: Interview Questions](chapters/chapter-22-system-design/12-interview-questions.md)
- [ ] **Day 637** · 🔁 Review day (week 91): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 638** · [13: Practice Plan and Checklist](chapters/chapter-22-system-design/13-practice-plan-and-checklist.md)

### Chapter 23: Production Scenario Questions ⭐

Days 639–653 · about 14 hours · [chapter README](chapters/chapter-23-production-scenarios/README.md)

- [ ] **Day 639** · [01: How to Answer Production Scenario Questions](chapters/chapter-23-production-scenarios/01-how-to-answer-scenario-questions.md) + [02: A Pipeline Failed Halfway: Rerun Without Duplicates](chapters/chapter-23-production-scenarios/02-rerun-without-duplicates.md)
- [ ] **Day 640** · [03: The Source Added, Removed or Renamed a Column](chapters/chapter-23-production-scenarios/03-schema-evolution.md) + [04: Data Arrived 2 Days Late](chapters/chapter-23-production-scenarios/04-late-data.md) (part 1 of 2)
- [ ] **Day 641** · [04: Data Arrived 2 Days Late](chapters/chapter-23-production-scenarios/04-late-data.md) (part 2 of 2) + [05: Backfilling One Year of Historical Data](chapters/chapter-23-production-scenarios/05-backfill-one-year.md)
- [ ] **Day 642** · [06: A 20-Minute Job Now Takes 2 Hours](chapters/chapter-23-production-scenarios/06-slow-job.md)
- [ ] **Day 643** · [07: Executor OOM Errors](chapters/chapter-23-production-scenarios/07-executor-oom.md) + [08: Duplicate Records in the Target Table](chapters/chapter-23-production-scenarios/08-duplicates-in-target.md) (part 1 of 2)
- [ ] **Day 644** · 🔁 Review day (week 92): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 645** · [08: Duplicate Records in the Target Table](chapters/chapter-23-production-scenarios/08-duplicates-in-target.md) (part 2 of 2) + [09: Handling the Small-File Problem](chapters/chapter-23-production-scenarios/09-small-files.md)
- [ ] **Day 646** · [10: Reducing Cloud Cost by 30%](chapters/chapter-23-production-scenarios/10-reduce-cloud-cost.md) + [11: Full Load vs Incremental Load: When to Use Each](chapters/chapter-23-production-scenarios/11-full-vs-incremental.md)
- [ ] **Day 647** · [12: The Dev → Prod Deployment Process](chapters/chapter-23-production-scenarios/12-dev-to-prod-deployment.md) + [13: Mini Project: "The Dashboard Numbers Are Wrong"](chapters/chapter-23-production-scenarios/13-mini-project-wrong-dashboard-numbers.md) (part 1 of 2)
- [ ] **Day 648** · [13: Mini Project: "The Dashboard Numbers Are Wrong"](chapters/chapter-23-production-scenarios/13-mini-project-wrong-dashboard-numbers.md) (part 2 of 2)
- [ ] **Day 649** · [14: Exercises](chapters/chapter-23-production-scenarios/14-exercises.md) (part 1 of 2)
- [ ] **Day 650** · [14: Exercises](chapters/chapter-23-production-scenarios/14-exercises.md) (part 2 of 2)
- [ ] **Day 651** · 🔁 Review day (week 93): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 652** · [15: Solutions](chapters/chapter-23-production-scenarios/15-solutions.md) + [16: Interview Questions: the 12 Scenarios as 60-Second Answers](chapters/chapter-23-production-scenarios/16-interview-questions.md) (part 1 of 2)
- [ ] **Day 653** · [16: Interview Questions: the 12 Scenarios as 60-Second Answers](chapters/chapter-23-production-scenarios/16-interview-questions.md) (part 2 of 2) + [17: Practice Plan and Checklist](chapters/chapter-23-production-scenarios/17-practice-plan-and-checklist.md)

### Chapter 24: DSA Basics & Behavioral Rounds

Days 654–670 · about 16 hours · [chapter README](chapters/chapter-24-dsa-behavioral/README.md)

- [ ] **Day 654** · [01: DSA Rounds for Data Engineers, and the Python Toolkit](chapters/chapter-24-dsa-behavioral/01-dsa-rounds-for-data-engineers.md) + [02: Arrays, Strings, Hashmaps and Sets](chapters/chapter-24-dsa-behavioral/02-arrays-strings-hashmaps.md) (part 1 of 2)
- [ ] **Day 655** · [02: Arrays, Strings, Hashmaps and Sets](chapters/chapter-24-dsa-behavioral/02-arrays-strings-hashmaps.md) (part 2 of 2)
- [ ] **Day 656** · [03: Two Pointers and Sliding Window](chapters/chapter-24-dsa-behavioral/03-two-pointers-sliding-window.md) (part 1 of 2)
- [ ] **Day 657** · [03: Two Pointers and Sliding Window](chapters/chapter-24-dsa-behavioral/03-two-pointers-sliding-window.md) (part 2 of 2) + [04: Sorting and Binary Search](chapters/chapter-24-dsa-behavioral/04-sorting-binary-search.md) (part 1 of 2)
- [ ] **Day 658** · 🔁 Review day (week 94): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 659** · [04: Sorting and Binary Search](chapters/chapter-24-dsa-behavioral/04-sorting-binary-search.md) (part 2 of 2) + [05: Stacks, Queues and Heaps](chapters/chapter-24-dsa-behavioral/05-stacks-queues-heaps.md) (part 1 of 2)
- [ ] **Day 660** · [05: Stacks, Queues and Heaps](chapters/chapter-24-dsa-behavioral/05-stacks-queues-heaps.md) (part 2 of 2) + [06: Data Engineering Coding Problems](chapters/chapter-24-dsa-behavioral/06-data-engineering-coding-problems.md) (part 1 of 2)
- [ ] **Day 661** · [06: Data Engineering Coding Problems](chapters/chapter-24-dsa-behavioral/06-data-engineering-coding-problems.md) (part 2 of 2) + [07: The 75–100 Problem Plan](chapters/chapter-24-dsa-behavioral/07-practice-plan-100-problems.md)
- [ ] **Day 662** · [08: Behavioral Rounds and the STAR Format](chapters/chapter-24-dsa-behavioral/08-behavioral-star.md) + [09: Your Story Bank: Challenge, Failure, Conflict, Ownership, Tight Deadline](chapters/chapter-24-dsa-behavioral/09-story-bank.md) (part 1 of 2)
- [ ] **Day 663** · [09: Your Story Bank: Challenge, Failure, Conflict, Ownership, Tight Deadline](chapters/chapter-24-dsa-behavioral/09-story-bank.md) (part 2 of 2) + [10: "Explain Your Project End to End" (2-Minute and 10-Minute Versions)](chapters/chapter-24-dsa-behavioral/10-explain-your-project.md) (part 1 of 2)
- [ ] **Day 664** · [10: "Explain Your Project End to End" (2-Minute and 10-Minute Versions)](chapters/chapter-24-dsa-behavioral/10-explain-your-project.md) (part 2 of 2) + [11: Mini Project: A Mock Interview Loop](chapters/chapter-24-dsa-behavioral/11-mini-project-mock-interview-loop.md) (part 1 of 2)
- [ ] **Day 665** · 🔁 Review day (week 95): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 666** · [11: Mini Project: A Mock Interview Loop](chapters/chapter-24-dsa-behavioral/11-mini-project-mock-interview-loop.md) (part 2 of 2)
- [ ] **Day 667** · [12: Exercises](chapters/chapter-24-dsa-behavioral/12-exercises.md) (part 1 of 2)
- [ ] **Day 668** · [12: Exercises](chapters/chapter-24-dsa-behavioral/12-exercises.md) (part 2 of 2)
- [ ] **Day 669** · [13: Solutions](chapters/chapter-24-dsa-behavioral/13-solutions.md) + [14: Interview Questions](chapters/chapter-24-dsa-behavioral/14-interview-questions.md) (part 1 of 2)
- [ ] **Day 670** · [14: Interview Questions](chapters/chapter-24-dsa-behavioral/14-interview-questions.md) (part 2 of 2) + [15: Practice Plan and Checklist](chapters/chapter-24-dsa-behavioral/15-practice-plan-and-checklist.md)

## Part G: Architect skills

### Chapter 25: Architecture Patterns & Trade-offs

Days 671–689 · about 16 hours · [chapter README](chapters/chapter-25-architecture-patterns/README.md)

- [ ] **Day 671** · [01 · Lambda vs Kappa vs Lakehouse ⭐⭐](chapters/chapter-25-architecture-patterns/01-lambda-kappa-lakehouse.md)
- [ ] **Day 672** · 🔁 Review day (week 96): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 673** · [02 · Medallion at Company Scale ⭐⭐](chapters/chapter-25-architecture-patterns/02-medallion-at-company-scale.md) + [03 · Data Mesh, Data Fabric and Team Models ⭐⭐](chapters/chapter-25-architecture-patterns/03-data-mesh-fabric-team-models.md) (part 1 of 2)
- [ ] **Day 674** · [03 · Data Mesh, Data Fabric and Team Models ⭐⭐](chapters/chapter-25-architecture-patterns/03-data-mesh-fabric-team-models.md) (part 2 of 2) + [04 · Event-Driven Architecture, Event Sourcing and CQRS ⭐](chapters/chapter-25-architecture-patterns/04-event-driven-event-sourcing-cqrs.md) (part 1 of 2)
- [ ] **Day 675** · [04 · Event-Driven Architecture, Event Sourcing and CQRS ⭐](chapters/chapter-25-architecture-patterns/04-event-driven-event-sourcing-cqrs.md) (part 2 of 2) + [05 · Warehouse vs Lakehouse; Delta vs Iceberg vs Hudi ⭐⭐](chapters/chapter-25-architecture-patterns/05-warehouse-lakehouse-table-formats.md) (part 1 of 2)
- [ ] **Day 676** · [05 · Warehouse vs Lakehouse; Delta vs Iceberg vs Hudi ⭐⭐](chapters/chapter-25-architecture-patterns/05-warehouse-lakehouse-table-formats.md) (part 2 of 2) + [06 · Batch vs Streaming, and Real-time Analytics Stores ⭐⭐](chapters/chapter-25-architecture-patterns/06-batch-streaming-realtime-olap.md) (part 1 of 2)
- [ ] **Day 677** · [06 · Batch vs Streaming, and Real-time Analytics Stores ⭐⭐](chapters/chapter-25-architecture-patterns/06-batch-streaming-realtime-olap.md) (part 2 of 2) + [07 · Build vs Buy, Managed vs Self-hosted, Polyglot Persistence ⭐⭐](chapters/chapter-25-architecture-patterns/07-build-vs-buy-polyglot-persistence.md) (part 1 of 2)
- [ ] **Day 678** · [07 · Build vs Buy, Managed vs Self-hosted, Polyglot Persistence ⭐⭐](chapters/chapter-25-architecture-patterns/07-build-vs-buy-polyglot-persistence.md) (part 2 of 2) + [08 · Architecture Decision Records (ADRs) ⭐⭐](chapters/chapter-25-architecture-patterns/08-architecture-decision-records.md)
- [ ] **Day 679** · 🔁 Review day (week 97): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 680** · [09 · Semantic Layer / Metrics Layer ⭐⭐](chapters/chapter-25-architecture-patterns/09-semantic-layer.md) + [10 · Data Contracts ⭐⭐](chapters/chapter-25-architecture-patterns/10-data-contracts.md) (part 1 of 2)
- [ ] **Day 681** · [10 · Data Contracts ⭐⭐](chapters/chapter-25-architecture-patterns/10-data-contracts.md) (part 2 of 2) + [11 · Sharing Data, Reverse ETL, APIs and Feature Serving ⭐](chapters/chapter-25-architecture-patterns/11-sharing-reverse-etl-feature-serving.md) (part 1 of 2)
- [ ] **Day 682** · [11 · Sharing Data, Reverse ETL, APIs and Feature Serving ⭐](chapters/chapter-25-architecture-patterns/11-sharing-reverse-etl-feature-serving.md) (part 2 of 2) + [12 · Mini Project: FoodRun Architecture Decision Pack ⭐⭐](chapters/chapter-25-architecture-patterns/12-mini-project-foodrun-decision-pack.md) (part 1 of 3)
- [ ] **Day 683** · [12 · Mini Project: FoodRun Architecture Decision Pack ⭐⭐](chapters/chapter-25-architecture-patterns/12-mini-project-foodrun-decision-pack.md) (part 2 of 3)
- [ ] **Day 684** · [12 · Mini Project: FoodRun Architecture Decision Pack ⭐⭐](chapters/chapter-25-architecture-patterns/12-mini-project-foodrun-decision-pack.md) (part 3 of 3) + [13 · Exercises](chapters/chapter-25-architecture-patterns/13-exercises.md) (part 1 of 3)
- [ ] **Day 685** · [13 · Exercises](chapters/chapter-25-architecture-patterns/13-exercises.md) (part 2 of 3)
- [ ] **Day 686** · 🔁 Review day (week 98): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 687** · [13 · Exercises](chapters/chapter-25-architecture-patterns/13-exercises.md) (part 3 of 3) + [14 · Solutions](chapters/chapter-25-architecture-patterns/14-solutions.md)
- [ ] **Day 688** · [15 · Interview Questions: Architecture Patterns & Trade-offs](chapters/chapter-25-architecture-patterns/15-interview-questions.md)
- [ ] **Day 689** · [16 · Practice Plan and Checklist](chapters/chapter-25-architecture-patterns/16-practice-plan-and-checklist.md)

### Chapter 26: Non-functional Requirements

Days 690–707 · about 16 hours · [chapter README](chapters/chapter-26-non-functional-requirements/README.md)

- [ ] **Day 690** · [01 · Capacity Estimation ⭐⭐](chapters/chapter-26-non-functional-requirements/01-capacity-estimation.md) + [02 · Throughput, Latency and Freshness Targets ⭐⭐](chapters/chapter-26-non-functional-requirements/02-throughput-latency-freshness.md) (part 1 of 2)
- [ ] **Day 691** · [02 · Throughput, Latency and Freshness Targets ⭐⭐](chapters/chapter-26-non-functional-requirements/02-throughput-latency-freshness.md) (part 2 of 2) + [03 · Data Layout That Survives 10× Growth ⭐⭐](chapters/chapter-26-non-functional-requirements/03-data-layout-for-10x-growth.md)
- [ ] **Day 692** · [04 · SLA vs SLO vs SLI, and Error Budgets ⭐⭐](chapters/chapter-26-non-functional-requirements/04-sla-slo-sli-error-budgets.md)
- [ ] **Day 693** · 🔁 Review day (week 99): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 694** · [05 · Idempotency, End-to-End Exactly-Once, Replay and Backfill ⭐⭐](chapters/chapter-26-non-functional-requirements/05-idempotency-exactly-once-replay-backfill.md)
- [ ] **Day 695** · [06 · Disaster Recovery: RPO and RTO ⭐⭐](chapters/chapter-26-non-functional-requirements/06-disaster-recovery-rpo-rto.md) + [07 · Failure Handling: Retries, Poison Messages and Dead-Letter Queues ⭐](chapters/chapter-26-non-functional-requirements/07-failure-handling-dlq-retries.md) (part 1 of 2)
- [ ] **Day 696** · [07 · Failure Handling: Retries, Poison Messages and Dead-Letter Queues ⭐](chapters/chapter-26-non-functional-requirements/07-failure-handling-dlq-retries.md) (part 2 of 2) + [08 · Identity, Least Privilege and Audit ⭐⭐](chapters/chapter-26-non-functional-requirements/08-identity-and-least-privilege.md)
- [ ] **Day 697** · [09 · Network, Encryption and Secrets ⭐⭐](chapters/chapter-26-non-functional-requirements/09-network-encryption-secrets.md)
- [ ] **Day 698** · [10 · Data Classification Driving Access Rules ⭐](chapters/chapter-26-non-functional-requirements/10-data-classification.md) + [11 · Cost Architecture 1: Unit Economics, Tagging, Showback and Chargeback ⭐⭐](chapters/chapter-26-non-functional-requirements/11-unit-economics-showback.md)
- [ ] **Day 699** · [12 · Cost Architecture 2: The Levers and the Guardrails ⭐⭐](chapters/chapter-26-non-functional-requirements/12-cost-levers-and-guardrails.md)
- [ ] **Day 700** · 🔁 Review day (week 100): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 701** · [13 · Mini Project: FoodRun NFR Scorecard ⭐⭐](chapters/chapter-26-non-functional-requirements/13-mini-project-foodrun-nfr-scorecard.md) (part 1 of 2)
- [ ] **Day 702** · [13 · Mini Project: FoodRun NFR Scorecard ⭐⭐](chapters/chapter-26-non-functional-requirements/13-mini-project-foodrun-nfr-scorecard.md) (part 2 of 2)
- [ ] **Day 703** · [14 · Exercises](chapters/chapter-26-non-functional-requirements/14-exercises.md) (part 1 of 2)
- [ ] **Day 704** · [14 · Exercises](chapters/chapter-26-non-functional-requirements/14-exercises.md) (part 2 of 2)
- [ ] **Day 705** · [15 · Solutions](chapters/chapter-26-non-functional-requirements/15-solutions.md) + [16 · Interview Questions: Non-functional Requirements](chapters/chapter-26-non-functional-requirements/16-interview-questions.md) (part 1 of 2)
- [ ] **Day 706** · [16 · Interview Questions: Non-functional Requirements](chapters/chapter-26-non-functional-requirements/16-interview-questions.md) (part 2 of 2) + [17 · Practice Plan and Checklist](chapters/chapter-26-non-functional-requirements/17-practice-plan-and-checklist.md)
- [ ] **Day 707** · 🔁 Review day (week 101): re-read the week's notes, redo one hard example, catch up

### Chapter 27: Platform Engineering & Operating Model

Days 708–723 · about 15 hours · [chapter README](chapters/chapter-27-platform-engineering/README.md)

- [ ] **Day 708** · [01 · Internal Data Platforms, Golden Paths and Self-serve Ingestion ⭐⭐](chapters/chapter-27-platform-engineering/01-golden-paths-self-serve.md)
- [ ] **Day 709** · [02 · Environment Layout: dev / test / prod, Workspaces and Cloud Accounts ⭐⭐](chapters/chapter-27-platform-engineering/02-environments-workspaces-accounts.md) + [03 · Infrastructure as Code at Scale: Modules and Policy as Code ⭐⭐⭐](chapters/chapter-27-platform-engineering/03-iac-at-scale-policy-as-code.md) (part 1 of 2)
- [ ] **Day 710** · [03 · Infrastructure as Code at Scale: Modules and Policy as Code ⭐⭐⭐](chapters/chapter-27-platform-engineering/03-iac-at-scale-policy-as-code.md) (part 2 of 2)
- [ ] **Day 711** · [04 · The Testing Pyramid for Pipelines, in CI/CD ⭐⭐](chapters/chapter-27-platform-engineering/04-testing-pyramid-for-pipelines.md) + [05 · Metadata, Catalog and Lineage Strategy ⭐⭐](chapters/chapter-27-platform-engineering/05-catalog-lineage-strategy.md) (part 1 of 2)
- [ ] **Day 712** · [05 · Metadata, Catalog and Lineage Strategy ⭐⭐](chapters/chapter-27-platform-engineering/05-catalog-lineage-strategy.md) (part 2 of 2) + [06 · Multi-cloud and Hybrid: When It's Worth It ⭐⭐](chapters/chapter-27-platform-engineering/06-multi-cloud-hybrid.md)
- [ ] **Day 713** · [07 · Migrations: Strangler Pattern, Parallel Runs and Reconciliation ⭐⭐⭐](chapters/chapter-27-platform-engineering/07-migrations-strangler-parallel-run.md)
- [ ] **Day 714** · 🔁 Review day (week 102): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 715** · [08 · Governance Operating Model: Owners, Stewards, Review Boards ⭐⭐](chapters/chapter-27-platform-engineering/08-governance-operating-model.md) + [09 · The AI Data Platform: RAG at Scale, Index Refresh, Evaluation, Guardrails, Cost ⭐⭐⭐](chapters/chapter-27-platform-engineering/09-ai-data-platform.md) (part 1 of 2)
- [ ] **Day 716** · [09 · The AI Data Platform: RAG at Scale, Index Refresh, Evaluation, Guardrails, Cost ⭐⭐⭐](chapters/chapter-27-platform-engineering/09-ai-data-platform.md) (part 2 of 2) + [10 · Mini Project: The FoodRun Data Platform Blueprint ⭐⭐⭐](chapters/chapter-27-platform-engineering/10-mini-project-foodrun-platform-blueprint.md) (part 1 of 3)
- [ ] **Day 717** · [10 · Mini Project: The FoodRun Data Platform Blueprint ⭐⭐⭐](chapters/chapter-27-platform-engineering/10-mini-project-foodrun-platform-blueprint.md) (part 2 of 3)
- [ ] **Day 718** · [10 · Mini Project: The FoodRun Data Platform Blueprint ⭐⭐⭐](chapters/chapter-27-platform-engineering/10-mini-project-foodrun-platform-blueprint.md) (part 3 of 3)
- [ ] **Day 719** · [11 · Exercises](chapters/chapter-27-platform-engineering/11-exercises.md) (part 1 of 2)
- [ ] **Day 720** · [11 · Exercises](chapters/chapter-27-platform-engineering/11-exercises.md) (part 2 of 2)
- [ ] **Day 721** · 🔁 Review day (week 103): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 722** · [12 · Solutions](chapters/chapter-27-platform-engineering/12-solutions.md) + [13 · Interview Questions: Platform Engineering and Operating Model](chapters/chapter-27-platform-engineering/13-interview-questions.md) (part 1 of 2)
- [ ] **Day 723** · [13 · Interview Questions: Platform Engineering and Operating Model](chapters/chapter-27-platform-engineering/13-interview-questions.md) (part 2 of 2) + [14 · Practice Plan and Checklist](chapters/chapter-27-platform-engineering/14-practice-plan-and-checklist.md)

### Chapter 28: Architect Skills Beyond Technology

Days 724–738 · about 14 hours · [chapter README](chapters/chapter-28-architect-skills/README.md)

- [ ] **Day 724** · [01 · Turning a Business Problem into Requirements ⭐⭐](chapters/chapter-28-architect-skills/01-requirements-from-business-problems.md) + [02 · Clear Diagrams: the C4 Model and Data-flow Diagrams ⭐⭐](chapters/chapter-28-architect-skills/02-c4-and-data-flow-diagrams.md) (part 1 of 2)
- [ ] **Day 725** · [02 · Clear Diagrams: the C4 Model and Data-flow Diagrams ⭐⭐](chapters/chapter-28-architect-skills/02-c4-and-data-flow-diagrams.md) (part 2 of 2) + [03 · Writing Design Docs ⭐⭐](chapters/chapter-28-architect-skills/03-writing-design-docs.md) (part 1 of 2)
- [ ] **Day 726** · [03 · Writing Design Docs ⭐⭐](chapters/chapter-28-architect-skills/03-writing-design-docs.md) (part 2 of 2) + [04 · Explaining Trade-offs to Non-technical People ⭐⭐](chapters/chapter-28-architect-skills/04-explaining-tradeoffs-to-non-technical-people.md)
- [ ] **Day 727** · [05 · Estimating Effort and Planning a Phased Delivery Roadmap ⭐⭐](chapters/chapter-28-architect-skills/05-estimation-and-phased-roadmaps.md) + [06 · Reviewing Other Engineers' Designs and Code ⭐⭐](chapters/chapter-28-architect-skills/06-reviewing-designs-and-code.md) (part 1 of 2)
- [ ] **Day 728** · 🔁 Review day (week 104): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 729** · [06 · Reviewing Other Engineers' Designs and Code ⭐⭐](chapters/chapter-28-architect-skills/06-reviewing-designs-and-code.md) (part 2 of 2) + [07 · Mentoring Juniors ⭐](chapters/chapter-28-architect-skills/07-mentoring-juniors.md)
- [ ] **Day 730** · [08 · Working with Stakeholders, Including Saying "No" with Reasons ⭐⭐](chapters/chapter-28-architect-skills/08-stakeholders-and-saying-no.md) + [09 · The Architect Practice Ladder ⭐⭐](chapters/chapter-28-architect-skills/09-architect-practice-ladder.md)
- [ ] **Day 731** · [10 · Mini Project: FoodRun's Data Platform Design Doc, 1,000 to 10 Million Orders a Day ⭐⭐⭐](chapters/chapter-28-architect-skills/10-mini-project-foodrun-design-doc.md) (part 1 of 3)
- [ ] **Day 732** · [10 · Mini Project: FoodRun's Data Platform Design Doc, 1,000 to 10 Million Orders a Day ⭐⭐⭐](chapters/chapter-28-architect-skills/10-mini-project-foodrun-design-doc.md) (part 2 of 3)
- [ ] **Day 733** · [10 · Mini Project: FoodRun's Data Platform Design Doc, 1,000 to 10 Million Orders a Day ⭐⭐⭐](chapters/chapter-28-architect-skills/10-mini-project-foodrun-design-doc.md) (part 3 of 3)
- [ ] **Day 734** · [11 · Exercises](chapters/chapter-28-architect-skills/11-exercises.md) (part 1 of 2)
- [ ] **Day 735** · 🔁 Review day (week 105): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 736** · [11 · Exercises](chapters/chapter-28-architect-skills/11-exercises.md) (part 2 of 2)
- [ ] **Day 737** · [12 · Solutions](chapters/chapter-28-architect-skills/12-solutions.md) + [13 · Interview Questions: Architect Skills Beyond Technology](chapters/chapter-28-architect-skills/13-interview-questions.md) (part 1 of 2)
- [ ] **Day 738** · [13 · Interview Questions: Architect Skills Beyond Technology](chapters/chapter-28-architect-skills/13-interview-questions.md) (part 2 of 2) + [14 · Practice Plan, Checklist and What Comes Next](chapters/chapter-28-architect-skills/14-practice-plan-and-checklist.md)

## Part H: Gap fill: deeper tools and extra platforms

*Pick by job target*

### Chapter 29: Interview Playbook (Product Analytics SQL, Loops, Take-Homes, Offers)

Days 739–766 · about 24 hours · [chapter README](chapters/chapter-29-interview-playbook/README.md)

- [ ] **Day 739** · [01: How Data Engineering Interview Loops Work](chapters/chapter-29-interview-playbook/01-how-de-interview-loops-work.md) + [02: Levels and What Each One Is Expected to Show](chapters/chapter-29-interview-playbook/02-levels-and-expectations.md)
- [ ] **Day 740** · [03: Product and Big-Tech Company Loops](chapters/chapter-29-interview-playbook/03-product-company-loops.md) + [04: IT Services, Consulting and GCC Loops](chapters/chapter-29-interview-playbook/04-services-and-gcc-loops.md)
- [ ] **Day 741** · [05: Product-Analytics SQL (DAU, Retention, Funnels, Cohorts, A/B)](chapters/chapter-29-interview-playbook/05-product-analytics-sql.md) (part 1 of 3)
- [ ] **Day 742** · 🔁 Review day (week 106): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 743** · [05: Product-Analytics SQL (DAU, Retention, Funnels, Cohorts, A/B)](chapters/chapter-29-interview-playbook/05-product-analytics-sql.md) (part 2 of 3)
- [ ] **Day 744** · [05: Product-Analytics SQL (DAU, Retention, Funnels, Cohorts, A/B)](chapters/chapter-29-interview-playbook/05-product-analytics-sql.md) (part 3 of 3)
- [ ] **Day 745** · [06: Metric Diagnosis ("Orders Dropped 12%: Why?")](chapters/chapter-29-interview-playbook/06-metric-diagnosis.md) + [07: PySpark Live Coding](chapters/chapter-29-interview-playbook/07-pyspark-live-coding.md) (part 1 of 3)
- [ ] **Day 746** · [07: PySpark Live Coding](chapters/chapter-29-interview-playbook/07-pyspark-live-coding.md) (part 2 of 3)
- [ ] **Day 747** · [07: PySpark Live Coding](chapters/chapter-29-interview-playbook/07-pyspark-live-coding.md) (part 3 of 3) + [08: Take-Home Assignments](chapters/chapter-29-interview-playbook/08-take-home-assignments.md) (part 1 of 4)
- [ ] **Day 748** · [08: Take-Home Assignments](chapters/chapter-29-interview-playbook/08-take-home-assignments.md) (part 2 of 4)
- [ ] **Day 749** · 🔁 Review day (week 107): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 750** · [08: Take-Home Assignments](chapters/chapter-29-interview-playbook/08-take-home-assignments.md) (part 3 of 4)
- [ ] **Day 751** · [08: Take-Home Assignments](chapters/chapter-29-interview-playbook/08-take-home-assignments.md) (part 4 of 4) + [09: AI-Assisted Interview Rounds](chapters/chapter-29-interview-playbook/09-ai-assisted-rounds.md) (part 1 of 2)
- [ ] **Day 752** · [09: AI-Assisted Interview Rounds](chapters/chapter-29-interview-playbook/09-ai-assisted-rounds.md) (part 2 of 2) + [10: Resume, LinkedIn and the Recruiter Screen](chapters/chapter-29-interview-playbook/10-resume-linkedin-recruiter-screen.md)
- [ ] **Day 753** · [11: Revision Cheat Sheets (the Night Before)](chapters/chapter-29-interview-playbook/11-revision-cheat-sheets.md)
- [ ] **Day 754** · [12: Master Question Index](chapters/chapter-29-interview-playbook/12-master-question-index.md) + [13: Revision Plans: 30, 14 and 7 Days](chapters/chapter-29-interview-playbook/13-revision-plans.md) + [14: Offers and Negotiation](chapters/chapter-29-interview-playbook/14-offers-and-negotiation.md)
- [ ] **Day 755** · [15: Mini Project: A Full Mock Loop](chapters/chapter-29-interview-playbook/15-mini-project-full-mock-loop.md) (part 1 of 6)
- [ ] **Day 756** · 🔁 Review day (week 108): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 757** · [15: Mini Project: A Full Mock Loop](chapters/chapter-29-interview-playbook/15-mini-project-full-mock-loop.md) (part 2 of 6)
- [ ] **Day 758** · [15: Mini Project: A Full Mock Loop](chapters/chapter-29-interview-playbook/15-mini-project-full-mock-loop.md) (part 3 of 6)
- [ ] **Day 759** · [15: Mini Project: A Full Mock Loop](chapters/chapter-29-interview-playbook/15-mini-project-full-mock-loop.md) (part 4 of 6)
- [ ] **Day 760** · [15: Mini Project: A Full Mock Loop](chapters/chapter-29-interview-playbook/15-mini-project-full-mock-loop.md) (part 5 of 6)
- [ ] **Day 761** · [15: Mini Project: A Full Mock Loop](chapters/chapter-29-interview-playbook/15-mini-project-full-mock-loop.md) (part 6 of 6) + [16: Exercises](chapters/chapter-29-interview-playbook/16-exercises.md) (part 1 of 3)
- [ ] **Day 762** · [16: Exercises](chapters/chapter-29-interview-playbook/16-exercises.md) (part 2 of 3)
- [ ] **Day 763** · 🔁 Review day (week 109): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 764** · [16: Exercises](chapters/chapter-29-interview-playbook/16-exercises.md) (part 3 of 3) + [17: Solutions](chapters/chapter-29-interview-playbook/17-solutions.md)
- [ ] **Day 765** · [18: Interview Questions](chapters/chapter-29-interview-playbook/18-interview-questions.md)
- [ ] **Day 766** · [19: Practice Plan and Checklist](chapters/chapter-29-interview-playbook/19-practice-plan-and-checklist.md)

### Chapter 30: BI, Reporting & Dashboards

Days 767–789 · about 21 hours · [chapter README](chapters/chapter-30-bi-reporting-dashboards/README.md)

- [ ] **Day 767** · [01: Where BI Fits, and the Tool Landscape](chapters/chapter-30-bi-reporting-dashboards/01-where-bi-fits.md) + [02: KPI and Metric Design](chapters/chapter-30-bi-reporting-dashboards/02-kpi-and-metric-design.md)
- [ ] **Day 768** · [03: Modeling for BI: Star Schemas, Date Dimensions and Rollups](chapters/chapter-30-bi-reporting-dashboards/03-modeling-for-bi.md)
- [ ] **Day 769** · [04: The Semantic Layer: Define a Metric Once](chapters/chapter-30-bi-reporting-dashboards/04-semantic-layer.md) (part 1 of 2)
- [ ] **Day 770** · 🔁 Review day (week 110): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 771** · [04: The Semantic Layer: Define a Metric Once](chapters/chapter-30-bi-reporting-dashboards/04-semantic-layer.md) (part 2 of 2) + [05: Power BI for Data Engineers](chapters/chapter-30-bi-reporting-dashboards/05-power-bi-for-data-engineers.md) (part 1 of 2)
- [ ] **Day 772** · [05: Power BI for Data Engineers](chapters/chapter-30-bi-reporting-dashboards/05-power-bi-for-data-engineers.md) (part 2 of 2)
- [ ] **Day 773** · [06: Tableau and Looker for Data Engineers](chapters/chapter-30-bi-reporting-dashboards/06-tableau-and-looker.md)
- [ ] **Day 774** · [07: Open-Source, Code-First and Platform-Native BI](chapters/chapter-30-bi-reporting-dashboards/07-open-source-and-platform-bi.md) + [08: Dashboard Design That People Can Read](chapters/chapter-30-bi-reporting-dashboards/08-dashboard-design.md) (part 1 of 2)
- [ ] **Day 775** · [08: Dashboard Design That People Can Read](chapters/chapter-30-bi-reporting-dashboards/08-dashboard-design.md) (part 2 of 2) + [09: Dashboard Performance](chapters/chapter-30-bi-reporting-dashboards/09-dashboard-performance.md) (part 1 of 2)
- [ ] **Day 776** · [09: Dashboard Performance](chapters/chapter-30-bi-reporting-dashboards/09-dashboard-performance.md) (part 2 of 2) + [10: Testing Dashboard Numbers](chapters/chapter-30-bi-reporting-dashboards/10-testing-dashboard-numbers.md) (part 1 of 2)
- [ ] **Day 777** · 🔁 Review day (week 111): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 778** · [10: Testing Dashboard Numbers](chapters/chapter-30-bi-reporting-dashboards/10-testing-dashboard-numbers.md) (part 2 of 2) + [11: Scheduled Reports and Delivery](chapters/chapter-30-bi-reporting-dashboards/11-scheduled-reports-and-delivery.md)
- [ ] **Day 779** · [12: Security, RLS, Governance and Embedded Analytics](chapters/chapter-30-bi-reporting-dashboards/12-security-rls-governance-embedded.md)
- [ ] **Day 780** · [13: Mini Project: FoodRun Executive Dashboard](chapters/chapter-30-bi-reporting-dashboards/13-mini-project-foodrun-exec-dashboard.md) (part 1 of 5)
- [ ] **Day 781** · [13: Mini Project: FoodRun Executive Dashboard](chapters/chapter-30-bi-reporting-dashboards/13-mini-project-foodrun-exec-dashboard.md) (part 2 of 5)
- [ ] **Day 782** · [13: Mini Project: FoodRun Executive Dashboard](chapters/chapter-30-bi-reporting-dashboards/13-mini-project-foodrun-exec-dashboard.md) (part 3 of 5)
- [ ] **Day 783** · [13: Mini Project: FoodRun Executive Dashboard](chapters/chapter-30-bi-reporting-dashboards/13-mini-project-foodrun-exec-dashboard.md) (part 4 of 5)
- [ ] **Day 784** · 🔁 Review day (week 112): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 785** · [13: Mini Project: FoodRun Executive Dashboard](chapters/chapter-30-bi-reporting-dashboards/13-mini-project-foodrun-exec-dashboard.md) (part 5 of 5)
- [ ] **Day 786** · [14: Exercises](chapters/chapter-30-bi-reporting-dashboards/14-exercises.md) (part 1 of 2)
- [ ] **Day 787** · [14: Exercises](chapters/chapter-30-bi-reporting-dashboards/14-exercises.md) (part 2 of 2)
- [ ] **Day 788** · [15: Solutions](chapters/chapter-30-bi-reporting-dashboards/15-solutions.md) + [16: Interview Questions](chapters/chapter-30-bi-reporting-dashboards/16-interview-questions.md) (part 1 of 2)
- [ ] **Day 789** · [16: Interview Questions](chapters/chapter-30-bi-reporting-dashboards/16-interview-questions.md) (part 2 of 2) + [17: Practice Plan and Checklist](chapters/chapter-30-bi-reporting-dashboards/17-practice-plan-and-checklist.md)

### Chapter 31: End-to-end Capstone: the FoodRun Orders Platform

Days 790–806 · about 15 hours · [chapter README](chapters/chapter-31-end-to-end-capstone/README.md)

- [ ] **Day 790** · [01: The Capstone Brief and Architecture](chapters/chapter-31-end-to-end-capstone/01-capstone-brief-and-architecture.md) + [02: The Local Stack (Docker Compose)](chapters/chapter-31-end-to-end-capstone/02-local-stack-docker-compose.md)
- [ ] **Day 791** · 🔁 Review day (week 113): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 792** · [03: Sources and Change Data Capture](chapters/chapter-31-end-to-end-capstone/03-sources-and-cdc.md)
- [ ] **Day 793** · [04: Bronze: Streaming Kafka into Delta](chapters/chapter-31-end-to-end-capstone/04-bronze-streaming-ingestion.md) + [05: Ingesting a REST API](chapters/chapter-31-end-to-end-capstone/05-api-ingestion.md)
- [ ] **Day 794** · [06: Silver: CDC to Current State, SCD2, Dedupe and Quarantine](chapters/chapter-31-end-to-end-capstone/06-silver-cdc-merge-scd2.md) (part 1 of 2)
- [ ] **Day 795** · [06: Silver: CDC to Current State, SCD2, Dedupe and Quarantine](chapters/chapter-31-end-to-end-capstone/06-silver-cdc-merge-scd2.md) (part 2 of 2) + [07: The Warehouse with dbt](chapters/chapter-31-end-to-end-capstone/07-warehouse-with-dbt.md) (part 1 of 2)
- [ ] **Day 796** · [07: The Warehouse with dbt](chapters/chapter-31-end-to-end-capstone/07-warehouse-with-dbt.md) (part 2 of 2) + [08: Data Quality Gates](chapters/chapter-31-end-to-end-capstone/08-data-quality-gates.md)
- [ ] **Day 797** · [09: Orchestration with Airflow](chapters/chapter-31-end-to-end-capstone/09-orchestration-airflow.md) + [10: Serving: the Operations Dashboard](chapters/chapter-31-end-to-end-capstone/10-serving-ops-dashboard.md)
- [ ] **Day 798** · 🔁 Review day (week 114): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 799** · [11: Testing and CI/CD](chapters/chapter-31-end-to-end-capstone/11-testing-and-ci-cd.md) + [12: Observability and Failure Drills](chapters/chapter-31-end-to-end-capstone/12-observability-and-failure-drills.md) (part 1 of 2)
- [ ] **Day 800** · [12: Observability and Failure Drills](chapters/chapter-31-end-to-end-capstone/12-observability-and-failure-drills.md) (part 2 of 2) + [13: Taking It to the Cloud](chapters/chapter-31-end-to-end-capstone/13-taking-it-to-the-cloud.md) (part 1 of 2)
- [ ] **Day 801** · [13: Taking It to the Cloud](chapters/chapter-31-end-to-end-capstone/13-taking-it-to-the-cloud.md) (part 2 of 2) + [14: Presenting the Capstone (Resume, Story, Demo)](chapters/chapter-31-end-to-end-capstone/14-presenting-the-capstone.md)
- [ ] **Day 802** · [15: Exercises (Extend the Platform)](chapters/chapter-31-end-to-end-capstone/15-exercises.md) (part 1 of 2)
- [ ] **Day 803** · [15: Exercises (Extend the Platform)](chapters/chapter-31-end-to-end-capstone/15-exercises.md) (part 2 of 2)
- [ ] **Day 804** · [16: Solutions](chapters/chapter-31-end-to-end-capstone/16-solutions.md) + [17: Interview Questions](chapters/chapter-31-end-to-end-capstone/17-interview-questions.md) (part 1 of 2)
- [ ] **Day 805** · 🔁 Review day (week 115): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 806** · [17: Interview Questions](chapters/chapter-31-end-to-end-capstone/17-interview-questions.md) (part 2 of 2) + [18: Practice Plan and Checklist](chapters/chapter-31-end-to-end-capstone/18-practice-plan-and-checklist.md)

### Chapter 32: Snowflake for Data Engineers

Days 807–826 · about 18 hours · [chapter README](chapters/chapter-32-snowflake/README.md)

- [ ] **Day 807** · [01: Snowflake Architecture](chapters/chapter-32-snowflake/01-snowflake-architecture.md) + [02: Loading Data: Stages, COPY INTO, Snowpipe, Streaming](chapters/chapter-32-snowflake/02-loading-data.md) (part 1 of 2)
- [ ] **Day 808** · [02: Loading Data: Stages, COPY INTO, Snowpipe, Streaming](chapters/chapter-32-snowflake/02-loading-data.md) (part 2 of 2) + [03: Semi-Structured Data: VARIANT and FLATTEN](chapters/chapter-32-snowflake/03-semi-structured-data.md) (part 1 of 2)
- [ ] **Day 809** · [03: Semi-Structured Data: VARIANT and FLATTEN](chapters/chapter-32-snowflake/03-semi-structured-data.md) (part 2 of 2) + [04: Transformations: QUALIFY, MERGE and SCD2](chapters/chapter-32-snowflake/04-transformations-merge-qualify-scd2.md) (part 1 of 2)
- [ ] **Day 810** · [04: Transformations: QUALIFY, MERGE and SCD2](chapters/chapter-32-snowflake/04-transformations-merge-qualify-scd2.md) (part 2 of 2) + [05: Streams, Tasks and Dynamic Tables](chapters/chapter-32-snowflake/05-streams-tasks-dynamic-tables.md) (part 1 of 2)
- [ ] **Day 811** · [05: Streams, Tasks and Dynamic Tables](chapters/chapter-32-snowflake/05-streams-tasks-dynamic-tables.md) (part 2 of 2) + [06: Performance: Pruning, Clustering, Caches and Warehouse Sizing](chapters/chapter-32-snowflake/06-performance-and-pruning.md) (part 1 of 2)
- [ ] **Day 812** · 🔁 Review day (week 116): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 813** · [06: Performance: Pruning, Clustering, Caches and Warehouse Sizing](chapters/chapter-32-snowflake/06-performance-and-pruning.md) (part 2 of 2) + [07: Cost and FinOps](chapters/chapter-32-snowflake/07-cost-and-finops.md) (part 1 of 2)
- [ ] **Day 814** · [07: Cost and FinOps](chapters/chapter-32-snowflake/07-cost-and-finops.md) (part 2 of 2) + [08: Security, RBAC and Governance](chapters/chapter-32-snowflake/08-security-rbac-governance.md) (part 1 of 2)
- [ ] **Day 815** · [08: Security, RBAC and Governance](chapters/chapter-32-snowflake/08-security-rbac-governance.md) (part 2 of 2) + [09: Time Travel, Cloning and Data Sharing](chapters/chapter-32-snowflake/09-time-travel-cloning-sharing.md)
- [ ] **Day 816** · [10: Snowpark: Python (and Java/Scala) Inside Snowflake](chapters/chapter-32-snowflake/10-snowpark.md) + [11: AI, Iceberg and Newer Features (2025–2026)](chapters/chapter-32-snowflake/11-ai-iceberg-and-2026-features.md)
- [ ] **Day 817** · [12: Snowflake vs Databricks vs BigQuery (and Redshift, Fabric)](chapters/chapter-32-snowflake/12-snowflake-vs-databricks-vs-bigquery.md) + [13: Mini Project: FoodRun Orders on Snowflake](chapters/chapter-32-snowflake/13-mini-project-foodrun-on-snowflake.md) (part 1 of 4)
- [ ] **Day 818** · [13: Mini Project: FoodRun Orders on Snowflake](chapters/chapter-32-snowflake/13-mini-project-foodrun-on-snowflake.md) (part 2 of 4)
- [ ] **Day 819** · 🔁 Review day (week 117): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 820** · [13: Mini Project: FoodRun Orders on Snowflake](chapters/chapter-32-snowflake/13-mini-project-foodrun-on-snowflake.md) (part 3 of 4)
- [ ] **Day 821** · [13: Mini Project: FoodRun Orders on Snowflake](chapters/chapter-32-snowflake/13-mini-project-foodrun-on-snowflake.md) (part 4 of 4)
- [ ] **Day 822** · [14: Exercises](chapters/chapter-32-snowflake/14-exercises.md) (part 1 of 2)
- [ ] **Day 823** · [14: Exercises](chapters/chapter-32-snowflake/14-exercises.md) (part 2 of 2)
- [ ] **Day 824** · [15: Solutions](chapters/chapter-32-snowflake/15-solutions.md) + [16: Interview Questions](chapters/chapter-32-snowflake/16-interview-questions.md) (part 1 of 2)
- [ ] **Day 825** · [16: Interview Questions](chapters/chapter-32-snowflake/16-interview-questions.md) (part 2 of 2) + [17: Practice Plan and Checklist](chapters/chapter-32-snowflake/17-practice-plan-and-checklist.md)
- [ ] **Day 826** · 🔁 Review day (week 118): re-read the week's notes, redo one hard example, catch up

### Chapter 33: Google Cloud (GCP) Deep Dive

Days 827–849 · about 20 hours · [chapter README](chapters/chapter-33-gcp-deep-dive/README.md)

- [ ] **Day 827** · [01: Google Cloud for Data Engineers](chapters/chapter-33-gcp-deep-dive/01-gcp-for-data-engineers.md) + [02: Cloud Storage: the Landing Zone](chapters/chapter-33-gcp-deep-dive/02-cloud-storage.md) (part 1 of 2)
- [ ] **Day 828** · [02: Cloud Storage: the Landing Zone](chapters/chapter-33-gcp-deep-dive/02-cloud-storage.md) (part 2 of 2) + [03: BigQuery Architecture](chapters/chapter-33-gcp-deep-dive/03-bigquery-architecture.md) (part 1 of 2)
- [ ] **Day 829** · [03: BigQuery Architecture](chapters/chapter-33-gcp-deep-dive/03-bigquery-architecture.md) (part 2 of 2) + [04: BigQuery SQL: Nested Data, QUALIFY and MERGE](chapters/chapter-33-gcp-deep-dive/04-bigquery-sql-nested-data.md) (part 1 of 2)
- [ ] **Day 830** · [04: BigQuery SQL: Nested Data, QUALIFY and MERGE](chapters/chapter-33-gcp-deep-dive/04-bigquery-sql-nested-data.md) (part 2 of 2)
- [ ] **Day 831** · [05: BigQuery Performance and Cost](chapters/chapter-33-gcp-deep-dive/05-bigquery-performance-and-cost.md)
- [ ] **Day 832** · [06: Getting Data into BigQuery](chapters/chapter-33-gcp-deep-dive/06-loading-and-streaming-into-bigquery.md) + [07: Pub/Sub](chapters/chapter-33-gcp-deep-dive/07-pubsub.md) (part 1 of 2)
- [ ] **Day 833** · 🔁 Review day (week 119): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 834** · [07: Pub/Sub](chapters/chapter-33-gcp-deep-dive/07-pubsub.md) (part 2 of 2) + [08: Dataflow and Apache Beam](chapters/chapter-33-gcp-deep-dive/08-dataflow-and-apache-beam.md) (part 1 of 2)
- [ ] **Day 835** · [08: Dataflow and Apache Beam](chapters/chapter-33-gcp-deep-dive/08-dataflow-and-apache-beam.md) (part 2 of 2)
- [ ] **Day 836** · [09: Dataproc, Serverless Spark, Datastream and Kafka](chapters/chapter-33-gcp-deep-dive/09-dataproc-spark-and-cdc.md) + [10: Orchestration and Transformations: Composer, Workflows, Dataform](chapters/chapter-33-gcp-deep-dive/10-orchestration-composer-workflows-dataform.md) (part 1 of 2)
- [ ] **Day 837** · [10: Orchestration and Transformations: Composer, Workflows, Dataform](chapters/chapter-33-gcp-deep-dive/10-orchestration-composer-workflows-dataform.md) (part 2 of 2) + [11: Governance and Security on GCP](chapters/chapter-33-gcp-deep-dive/11-governance-and-security.md) (part 1 of 2)
- [ ] **Day 838** · [11: Governance and Security on GCP](chapters/chapter-33-gcp-deep-dive/11-governance-and-security.md) (part 2 of 2) + [12: Operational Stores: Bigtable, Spanner, Firestore, AlloyDB](chapters/chapter-33-gcp-deep-dive/12-operational-stores-bigtable-spanner.md) (part 1 of 2)
- [ ] **Day 839** · [12: Operational Stores: Bigtable, Spanner, Firestore, AlloyDB](chapters/chapter-33-gcp-deep-dive/12-operational-stores-bigtable-spanner.md) (part 2 of 2) + [13: BigQuery ML, Gemini and Newer GCP Data Features (2025–2026)](chapters/chapter-33-gcp-deep-dive/13-ai-and-2026-features.md)
- [ ] **Day 840** · 🔁 Review day (week 120): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 841** · [14: Mini Project: FoodRun Order Events on GCP](chapters/chapter-33-gcp-deep-dive/14-mini-project-foodrun-on-gcp.md) (part 1 of 4)
- [ ] **Day 842** · [14: Mini Project: FoodRun Order Events on GCP](chapters/chapter-33-gcp-deep-dive/14-mini-project-foodrun-on-gcp.md) (part 2 of 4)
- [ ] **Day 843** · [14: Mini Project: FoodRun Order Events on GCP](chapters/chapter-33-gcp-deep-dive/14-mini-project-foodrun-on-gcp.md) (part 3 of 4)
- [ ] **Day 844** · [14: Mini Project: FoodRun Order Events on GCP](chapters/chapter-33-gcp-deep-dive/14-mini-project-foodrun-on-gcp.md) (part 4 of 4) + [15: Exercises](chapters/chapter-33-gcp-deep-dive/15-exercises.md) (part 1 of 3)
- [ ] **Day 845** · [15: Exercises](chapters/chapter-33-gcp-deep-dive/15-exercises.md) (part 2 of 3)
- [ ] **Day 846** · [15: Exercises](chapters/chapter-33-gcp-deep-dive/15-exercises.md) (part 3 of 3) + [16: Solutions](chapters/chapter-33-gcp-deep-dive/16-solutions.md)
- [ ] **Day 847** · 🔁 Review day (week 121): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 848** · [17: Interview Questions](chapters/chapter-33-gcp-deep-dive/17-interview-questions.md)
- [ ] **Day 849** · [18: Practice Plan and Checklist](chapters/chapter-33-gcp-deep-dive/18-practice-plan-and-checklist.md)

### Chapter 34: Azure & Microsoft Fabric Deep Dive

Days 850–873 · about 21 hours · [chapter README](chapters/chapter-34-azure-fabric-deep-dive/README.md)

- [ ] **Day 850** · [01: Azure and Fabric for Data Engineers](chapters/chapter-34-azure-fabric-deep-dive/01-azure-and-fabric-for-data-engineers.md) + [02: ADLS Gen2 and OneLake Storage](chapters/chapter-34-azure-fabric-deep-dive/02-adls-onelake-storage.md) (part 1 of 2)
- [ ] **Day 851** · [02: ADLS Gen2 and OneLake Storage](chapters/chapter-34-azure-fabric-deep-dive/02-adls-onelake-storage.md) (part 2 of 2) + [03: Event Hubs and Streaming Ingestion](chapters/chapter-34-azure-fabric-deep-dive/03-event-hubs-and-streaming-ingestion.md) (part 1 of 2)
- [ ] **Day 852** · [03: Event Hubs and Streaming Ingestion](chapters/chapter-34-azure-fabric-deep-dive/03-event-hubs-and-streaming-ingestion.md) (part 2 of 2) + [04: Fabric Lakehouse with Spark and Delta](chapters/chapter-34-azure-fabric-deep-dive/04-fabric-lakehouse-spark-delta.md) (part 1 of 2)
- [ ] **Day 853** · [04: Fabric Lakehouse with Spark and Delta](chapters/chapter-34-azure-fabric-deep-dive/04-fabric-lakehouse-spark-delta.md) (part 2 of 2)
- [ ] **Day 854** · 🔁 Review day (week 122): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 855** · [05: Pipelines, Dataflows and Incremental Loads](chapters/chapter-34-azure-fabric-deep-dive/05-pipelines-dataflows-incremental-loads.md) (part 1 of 2)
- [ ] **Day 856** · [05: Pipelines, Dataflows and Incremental Loads](chapters/chapter-34-azure-fabric-deep-dive/05-pipelines-dataflows-incremental-loads.md) (part 2 of 2) + [06: Fabric Warehouse and T-SQL](chapters/chapter-34-azure-fabric-deep-dive/06-fabric-warehouse-tsql.md) (part 1 of 2)
- [ ] **Day 857** · [06: Fabric Warehouse and T-SQL](chapters/chapter-34-azure-fabric-deep-dive/06-fabric-warehouse-tsql.md) (part 2 of 2)
- [ ] **Day 858** · [07: Real-Time Intelligence with KQL](chapters/chapter-34-azure-fabric-deep-dive/07-real-time-intelligence-kql.md) (part 1 of 2)
- [ ] **Day 859** · [07: Real-Time Intelligence with KQL](chapters/chapter-34-azure-fabric-deep-dive/07-real-time-intelligence-kql.md) (part 2 of 2) + [08: Power BI, Direct Lake and Semantic Models](chapters/chapter-34-azure-fabric-deep-dive/08-power-bi-direct-lake-semantic-models.md)
- [ ] **Day 860** · [09: Security and Governance in Fabric and Azure](chapters/chapter-34-azure-fabric-deep-dive/09-security-governance-purview.md)
- [ ] **Day 861** · 🔁 Review day (week 123): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 862** · [10: Lifecycle, CI/CD and Monitoring](chapters/chapter-34-azure-fabric-deep-dive/10-lifecycle-cicd-monitoring.md)
- [ ] **Day 863** · [11: Azure Databricks, Synapse and ADF in the Fabric Era](chapters/chapter-34-azure-fabric-deep-dive/11-azure-databricks-synapse-adf.md) + [12: DP-700 Exam Map](chapters/chapter-34-azure-fabric-deep-dive/12-dp-700-exam-map.md)
- [ ] **Day 864** · [13: Mini Project: FoodRun on Fabric](chapters/chapter-34-azure-fabric-deep-dive/13-mini-project-foodrun-on-fabric.md) (part 1 of 4)
- [ ] **Day 865** · [13: Mini Project: FoodRun on Fabric](chapters/chapter-34-azure-fabric-deep-dive/13-mini-project-foodrun-on-fabric.md) (part 2 of 4)
- [ ] **Day 866** · [13: Mini Project: FoodRun on Fabric](chapters/chapter-34-azure-fabric-deep-dive/13-mini-project-foodrun-on-fabric.md) (part 3 of 4)
- [ ] **Day 867** · [13: Mini Project: FoodRun on Fabric](chapters/chapter-34-azure-fabric-deep-dive/13-mini-project-foodrun-on-fabric.md) (part 4 of 4) + [14: Exercises](chapters/chapter-34-azure-fabric-deep-dive/14-exercises.md) (part 1 of 3)
- [ ] **Day 868** · 🔁 Review day (week 124): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 869** · [14: Exercises](chapters/chapter-34-azure-fabric-deep-dive/14-exercises.md) (part 2 of 3)
- [ ] **Day 870** · [14: Exercises](chapters/chapter-34-azure-fabric-deep-dive/14-exercises.md) (part 3 of 3) + [15: Solutions](chapters/chapter-34-azure-fabric-deep-dive/15-solutions.md)
- [ ] **Day 871** · [16: Interview Questions](chapters/chapter-34-azure-fabric-deep-dive/16-interview-questions.md)
- [ ] **Day 872** · [17: Practice Plan and Checklist](chapters/chapter-34-azure-fabric-deep-dive/17-practice-plan-and-checklist.md) + [18: Fabric Runtime 2.0 and Materialized Lake Views](chapters/chapter-34-azure-fabric-deep-dive/18-fabric-runtime-2-and-materialized-lake-views.md) (part 1 of 2)
- [ ] **Day 873** · [18: Fabric Runtime 2.0 and Materialized Lake Views](chapters/chapter-34-azure-fabric-deep-dive/18-fabric-runtime-2-and-materialized-lake-views.md) (part 2 of 2)

### Chapter 35: Apache Flink & Managed Streaming

Days 874–894 · about 18 hours · [chapter README](chapters/chapter-35-flink-managed-streaming/README.md)

- [ ] **Day 874** · [01: Why Flink, and How It Runs](chapters/chapter-35-flink-managed-streaming/01-why-flink-and-architecture.md) + [02: The DataStream API](chapters/chapter-35-flink-managed-streaming/02-datastream-api.md) (part 1 of 2)
- [ ] **Day 875** · 🔁 Review day (week 125): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 876** · [02: The DataStream API](chapters/chapter-35-flink-managed-streaming/02-datastream-api.md) (part 2 of 2) + [03: Event Time, Watermarks and Windows](chapters/chapter-35-flink-managed-streaming/03-time-watermarks-windows.md) (part 1 of 2)
- [ ] **Day 877** · [03: Event Time, Watermarks and Windows](chapters/chapter-35-flink-managed-streaming/03-time-watermarks-windows.md) (part 2 of 2)
- [ ] **Day 878** · [04: Keyed State and Timers](chapters/chapter-35-flink-managed-streaming/04-state-and-timers.md) (part 1 of 2)
- [ ] **Day 879** · [04: Keyed State and Timers](chapters/chapter-35-flink-managed-streaming/04-state-and-timers.md) (part 2 of 2) + [05: Checkpoints, Savepoints and Exactly-Once](chapters/chapter-35-flink-managed-streaming/05-checkpoints-savepoints-exactly-once.md) (part 1 of 2)
- [ ] **Day 880** · [05: Checkpoints, Savepoints and Exactly-Once](chapters/chapter-35-flink-managed-streaming/05-checkpoints-savepoints-exactly-once.md) (part 2 of 2)
- [ ] **Day 881** · [06: Flink SQL: Changelogs, Deduplication and Streaming Joins](chapters/chapter-35-flink-managed-streaming/06-flink-sql-changelogs-joins.md) (part 1 of 2)
- [ ] **Day 882** · 🔁 Review day (week 126): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 883** · [06: Flink SQL: Changelogs, Deduplication and Streaming Joins](chapters/chapter-35-flink-managed-streaming/06-flink-sql-changelogs-joins.md) (part 2 of 2) + [07: CDC and the Streaming Lakehouse](chapters/chapter-35-flink-managed-streaming/07-cdc-and-streaming-lakehouse.md) (part 1 of 2)
- [ ] **Day 884** · [07: CDC and the Streaming Lakehouse](chapters/chapter-35-flink-managed-streaming/07-cdc-and-streaming-lakehouse.md) (part 2 of 2) + [08: Running Flink in Production](chapters/chapter-35-flink-managed-streaming/08-operations-and-tuning.md) (part 1 of 2)
- [ ] **Day 885** · [08: Running Flink in Production](chapters/chapter-35-flink-managed-streaming/08-operations-and-tuning.md) (part 2 of 2) + [09: Managed Streaming Services](chapters/chapter-35-flink-managed-streaming/09-managed-streaming-services.md)
- [ ] **Day 886** · [10: Choosing a Stream Processor (and Flink for AI)](chapters/chapter-35-flink-managed-streaming/10-choosing-a-stream-processor.md) + [11: Mini Project: FoodRun Live Operations](chapters/chapter-35-flink-managed-streaming/11-mini-project-foodrun-live-ops.md) (part 1 of 4)
- [ ] **Day 887** · [11: Mini Project: FoodRun Live Operations](chapters/chapter-35-flink-managed-streaming/11-mini-project-foodrun-live-ops.md) (part 2 of 4)
- [ ] **Day 888** · [11: Mini Project: FoodRun Live Operations](chapters/chapter-35-flink-managed-streaming/11-mini-project-foodrun-live-ops.md) (part 3 of 4)
- [ ] **Day 889** · 🔁 Review day (week 127): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 890** · [11: Mini Project: FoodRun Live Operations](chapters/chapter-35-flink-managed-streaming/11-mini-project-foodrun-live-ops.md) (part 4 of 4) + [12: Exercises](chapters/chapter-35-flink-managed-streaming/12-exercises.md) (part 1 of 3)
- [ ] **Day 891** · [12: Exercises](chapters/chapter-35-flink-managed-streaming/12-exercises.md) (part 2 of 3)
- [ ] **Day 892** · [12: Exercises](chapters/chapter-35-flink-managed-streaming/12-exercises.md) (part 3 of 3) + [13: Solutions](chapters/chapter-35-flink-managed-streaming/13-solutions.md) (part 1 of 2)
- [ ] **Day 893** · [13: Solutions](chapters/chapter-35-flink-managed-streaming/13-solutions.md) (part 2 of 2) + [14: Interview Questions](chapters/chapter-35-flink-managed-streaming/14-interview-questions.md) (part 1 of 2)
- [ ] **Day 894** · [14: Interview Questions](chapters/chapter-35-flink-managed-streaming/14-interview-questions.md) (part 2 of 2) + [15: Practice Plan and Checklist](chapters/chapter-35-flink-managed-streaming/15-practice-plan-and-checklist.md)

### Chapter 36: AI-Era Data Engineering

Days 895–914 · about 17 hours · [chapter README](chapters/chapter-36-ai-era-data-engineering/README.md)

- [ ] **Day 895** · [01: The AI-Era Data Engineering Map](chapters/chapter-36-ai-era-data-engineering/01-ai-era-data-engineering-map.md) + [02: LLM Calls Inside Pipelines](chapters/chapter-36-ai-era-data-engineering/02-llm-calls-inside-pipelines.md) (part 1 of 2)
- [ ] **Day 896** · 🔁 Review day (week 128): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 897** · [02: LLM Calls Inside Pipelines](chapters/chapter-36-ai-era-data-engineering/02-llm-calls-inside-pipelines.md) (part 2 of 2)
- [ ] **Day 898** · [03: Evaluating LLM Outputs](chapters/chapter-36-ai-era-data-engineering/03-evaluating-llm-outputs.md) (part 1 of 2)
- [ ] **Day 899** · [03: Evaluating LLM Outputs](chapters/chapter-36-ai-era-data-engineering/03-evaluating-llm-outputs.md) (part 2 of 2) + [04: AI Functions in Warehouse SQL](chapters/chapter-36-ai-era-data-engineering/04-ai-sql-functions-in-warehouses.md) (part 1 of 2)
- [ ] **Day 900** · [04: AI Functions in Warehouse SQL](chapters/chapter-36-ai-era-data-engineering/04-ai-sql-functions-in-warehouses.md) (part 2 of 2) + [05: Text-to-SQL and Semantic Layers](chapters/chapter-36-ai-era-data-engineering/05-text-to-sql-and-semantic-layers.md) (part 1 of 2)
- [ ] **Day 901** · [05: Text-to-SQL and Semantic Layers](chapters/chapter-36-ai-era-data-engineering/05-text-to-sql-and-semantic-layers.md) (part 2 of 2)
- [ ] **Day 902** · [06: MCP Servers Over Your Data](chapters/chapter-36-ai-era-data-engineering/06-mcp-servers-over-data.md) (part 1 of 2)
- [ ] **Day 903** · 🔁 Review day (week 129): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 904** · [06: MCP Servers Over Your Data](chapters/chapter-36-ai-era-data-engineering/06-mcp-servers-over-data.md) (part 2 of 2) + [07: AI Gateways and Governance](chapters/chapter-36-ai-era-data-engineering/07-ai-gateways-and-governance.md) (part 1 of 2)
- [ ] **Day 905** · [07: AI Gateways and Governance](chapters/chapter-36-ai-era-data-engineering/07-ai-gateways-and-governance.md) (part 2 of 2) + [08: Using AI Coding Assistants Safely](chapters/chapter-36-ai-era-data-engineering/08-ai-coding-assistants-safely.md)
- [ ] **Day 906** · [09: Agent-Ready Data Platforms](chapters/chapter-36-ai-era-data-engineering/09-agent-ready-data-platforms.md) + [10: Mini Project: FoodRun Review Insights](chapters/chapter-36-ai-era-data-engineering/10-mini-project-foodrun-review-insights.md) (part 1 of 4)
- [ ] **Day 907** · [10: Mini Project: FoodRun Review Insights](chapters/chapter-36-ai-era-data-engineering/10-mini-project-foodrun-review-insights.md) (part 2 of 4)
- [ ] **Day 908** · [10: Mini Project: FoodRun Review Insights](chapters/chapter-36-ai-era-data-engineering/10-mini-project-foodrun-review-insights.md) (part 3 of 4)
- [ ] **Day 909** · [10: Mini Project: FoodRun Review Insights](chapters/chapter-36-ai-era-data-engineering/10-mini-project-foodrun-review-insights.md) (part 4 of 4) + [11: Exercises](chapters/chapter-36-ai-era-data-engineering/11-exercises.md) (part 1 of 3)
- [ ] **Day 910** · 🔁 Review day (week 130): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 911** · [11: Exercises](chapters/chapter-36-ai-era-data-engineering/11-exercises.md) (part 2 of 3)
- [ ] **Day 912** · [11: Exercises](chapters/chapter-36-ai-era-data-engineering/11-exercises.md) (part 3 of 3) + [12: Solutions](chapters/chapter-36-ai-era-data-engineering/12-solutions.md) (part 1 of 2)
- [ ] **Day 913** · [12: Solutions](chapters/chapter-36-ai-era-data-engineering/12-solutions.md) (part 2 of 2) + [13: Interview Questions](chapters/chapter-36-ai-era-data-engineering/13-interview-questions.md) (part 1 of 2)
- [ ] **Day 914** · [13: Interview Questions](chapters/chapter-36-ai-era-data-engineering/13-interview-questions.md) (part 2 of 2) + [14: Practice Plan and Checklist](chapters/chapter-36-ai-era-data-engineering/14-practice-plan-and-checklist.md)

### Chapter 37: Real-Cloud Labs

Days 915–938 · about 20 hours · [chapter README](chapters/chapter-37-real-cloud-labs/README.md)

- [ ] **Day 915** · [01: Before You Start: Accounts, Budgets and the Teardown Habit](chapters/chapter-37-real-cloud-labs/01-before-you-start-accounts-budgets-teardown.md)
- [ ] **Day 916** · [02: AWS: S3, Glue, Athena and Step Functions](chapters/chapter-37-real-cloud-labs/02-aws-s3-glue-athena-step-functions.md) (part 1 of 3)
- [ ] **Day 917** · 🔁 Review day (week 131): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 918** · [02: AWS: S3, Glue, Athena and Step Functions](chapters/chapter-37-real-cloud-labs/02-aws-s3-glue-athena-step-functions.md) (part 2 of 3)
- [ ] **Day 919** · [02: AWS: S3, Glue, Athena and Step Functions](chapters/chapter-37-real-cloud-labs/02-aws-s3-glue-athena-step-functions.md) (part 3 of 3) + [03: Azure: ADLS Gen2, Data Factory and a Fabric Warehouse](chapters/chapter-37-real-cloud-labs/03-azure-adls-adf-fabric.md) (part 1 of 3)
- [ ] **Day 920** · [03: Azure: ADLS Gen2, Data Factory and a Fabric Warehouse](chapters/chapter-37-real-cloud-labs/03-azure-adls-adf-fabric.md) (part 2 of 3)
- [ ] **Day 921** · [03: Azure: ADLS Gen2, Data Factory and a Fabric Warehouse](chapters/chapter-37-real-cloud-labs/03-azure-adls-adf-fabric.md) (part 3 of 3) + [04: Google Cloud: GCS, BigQuery and Workflows](chapters/chapter-37-real-cloud-labs/04-gcp-gcs-bigquery-workflows.md) (part 1 of 3)
- [ ] **Day 922** · [04: Google Cloud: GCS, BigQuery and Workflows](chapters/chapter-37-real-cloud-labs/04-gcp-gcs-bigquery-workflows.md) (part 2 of 3)
- [ ] **Day 923** · [04: Google Cloud: GCS, BigQuery and Workflows](chapters/chapter-37-real-cloud-labs/04-gcp-gcs-bigquery-workflows.md) (part 3 of 3) + [05: Databricks Free Edition: Unity Catalog, Auto Loader and Lakeflow](chapters/chapter-37-real-cloud-labs/05-databricks-free-edition-lakeflow.md) (part 1 of 3)
- [ ] **Day 924** · 🔁 Review day (week 132): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 925** · [05: Databricks Free Edition: Unity Catalog, Auto Loader and Lakeflow](chapters/chapter-37-real-cloud-labs/05-databricks-free-edition-lakeflow.md) (part 2 of 3)
- [ ] **Day 926** · [05: Databricks Free Edition: Unity Catalog, Auto Loader and Lakeflow](chapters/chapter-37-real-cloud-labs/05-databricks-free-edition-lakeflow.md) (part 3 of 3) + [06: Snowflake Trial: Resource Monitors, COPY INTO and Dynamic Tables](chapters/chapter-37-real-cloud-labs/06-snowflake-trial-dynamic-tables.md) (part 1 of 2)
- [ ] **Day 927** · [06: Snowflake Trial: Resource Monitors, COPY INTO and Dynamic Tables](chapters/chapter-37-real-cloud-labs/06-snowflake-trial-dynamic-tables.md) (part 2 of 2)
- [ ] **Day 928** · [07: Cost: Estimating Before You Build and Reading the Bill After](chapters/chapter-37-real-cloud-labs/07-cost-estimation-and-reading-the-bill.md)
- [ ] **Day 929** · [08: Proving It: Portfolio Evidence and Interview Stories](chapters/chapter-37-real-cloud-labs/08-proving-it-portfolio-and-interview-stories.md) + [09: Mini Project: One Pipeline, Five Platforms](chapters/chapter-37-real-cloud-labs/09-mini-project-one-pipeline-five-platforms.md) (part 1 of 4)
- [ ] **Day 930** · [09: Mini Project: One Pipeline, Five Platforms](chapters/chapter-37-real-cloud-labs/09-mini-project-one-pipeline-five-platforms.md) (part 2 of 4)
- [ ] **Day 931** · 🔁 Review day (week 133): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 932** · [09: Mini Project: One Pipeline, Five Platforms](chapters/chapter-37-real-cloud-labs/09-mini-project-one-pipeline-five-platforms.md) (part 3 of 4)
- [ ] **Day 933** · [09: Mini Project: One Pipeline, Five Platforms](chapters/chapter-37-real-cloud-labs/09-mini-project-one-pipeline-five-platforms.md) (part 4 of 4) + [10: Exercises](chapters/chapter-37-real-cloud-labs/10-exercises.md) (part 1 of 3)
- [ ] **Day 934** · [10: Exercises](chapters/chapter-37-real-cloud-labs/10-exercises.md) (part 2 of 3)
- [ ] **Day 935** · [10: Exercises](chapters/chapter-37-real-cloud-labs/10-exercises.md) (part 3 of 3) + [11: Solutions](chapters/chapter-37-real-cloud-labs/11-solutions.md) (part 1 of 2)
- [ ] **Day 936** · [11: Solutions](chapters/chapter-37-real-cloud-labs/11-solutions.md) (part 2 of 2) + [12: Interview Questions](chapters/chapter-37-real-cloud-labs/12-interview-questions.md) (part 1 of 2)
- [ ] **Day 937** · [12: Interview Questions](chapters/chapter-37-real-cloud-labs/12-interview-questions.md) (part 2 of 2) + [13: Practice Plan and Checklist](chapters/chapter-37-real-cloud-labs/13-practice-plan-and-checklist.md)
- [ ] **Day 938** · 🔁 Review day (week 134): re-read the week's notes, redo one hard example, catch up

### Chapter 38: Extra Skills

Days 939–957 · about 17 hours · [chapter README](chapters/chapter-38-extra-skills/README.md)

- [ ] **Day 939** · [01: Spark in Scala and Java (a reading-first primer)](chapters/chapter-38-extra-skills/01-spark-scala-and-java-primer.md) (part 1 of 2)
- [ ] **Day 940** · [01: Spark in Scala and Java (a reading-first primer)](chapters/chapter-38-extra-skills/01-spark-scala-and-java-primer.md) (part 2 of 2) + [02: Single-node engines: Polars, DuckDB and Arrow](chapters/chapter-38-extra-skills/02-single-node-engines-polars-duckdb-arrow.md) (part 1 of 3)
- [ ] **Day 941** · [02: Single-node engines: Polars, DuckDB and Arrow](chapters/chapter-38-extra-skills/02-single-node-engines-polars-duckdb-arrow.md) (part 2 of 3)
- [ ] **Day 942** · [02: Single-node engines: Polars, DuckDB and Arrow](chapters/chapter-38-extra-skills/02-single-node-engines-polars-duckdb-arrow.md) (part 3 of 3) + [03: Choosing the engine (and when not to use Spark)](chapters/chapter-38-extra-skills/03-choosing-the-engine.md)
- [ ] **Day 943** · [04: Regulated domains: payments, health, finance, banking and privacy law](chapters/chapter-38-extra-skills/04-regulated-domains-pci-hipaa-sox-banking.md) (part 1 of 3)
- [ ] **Day 944** · [04: Regulated domains: payments, health, finance, banking and privacy law](chapters/chapter-38-extra-skills/04-regulated-domains-pci-hipaa-sox-banking.md) (part 2 of 3)
- [ ] **Day 945** · 🔁 Review day (week 135): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 946** · [04: Regulated domains: payments, health, finance, banking and privacy law](chapters/chapter-38-extra-skills/04-regulated-domains-pci-hipaa-sox-banking.md) (part 3 of 3) + [05: Other orchestrators and transform tools: Dagster, Prefect, Kestra, SQLMesh, dbt Fusion](chapters/chapter-38-extra-skills/05-other-orchestrators-and-transform-tools.md) (part 1 of 3)
- [ ] **Day 947** · [05: Other orchestrators and transform tools: Dagster, Prefect, Kestra, SQLMesh, dbt Fusion](chapters/chapter-38-extra-skills/05-other-orchestrators-and-transform-tools.md) (part 2 of 3)
- [ ] **Day 948** · [05: Other orchestrators and transform tools: Dagster, Prefect, Kestra, SQLMesh, dbt Fusion](chapters/chapter-38-extra-skills/05-other-orchestrators-and-transform-tools.md) (part 3 of 3) + [06: Enterprise ingestion: Excel, legacy files, SFTP, SAP and Salesforce](chapters/chapter-38-extra-skills/06-enterprise-ingestion-excel-legacy-sftp.md) (part 1 of 3)
- [ ] **Day 949** · [06: Enterprise ingestion: Excel, legacy files, SFTP, SAP and Salesforce](chapters/chapter-38-extra-skills/06-enterprise-ingestion-excel-legacy-sftp.md) (part 2 of 3)
- [ ] **Day 950** · [06: Enterprise ingestion: Excel, legacy files, SFTP, SAP and Salesforce](chapters/chapter-38-extra-skills/06-enterprise-ingestion-excel-legacy-sftp.md) (part 3 of 3) + [07: Mini project: FoodRun partner intake](chapters/chapter-38-extra-skills/07-mini-project-partner-intake.md) (part 1 of 3)
- [ ] **Day 951** · [07: Mini project: FoodRun partner intake](chapters/chapter-38-extra-skills/07-mini-project-partner-intake.md) (part 2 of 3)
- [ ] **Day 952** · 🔁 Review day (week 136): re-read the week's notes, redo one hard example, catch up
- [ ] **Day 953** · [07: Mini project: FoodRun partner intake](chapters/chapter-38-extra-skills/07-mini-project-partner-intake.md) (part 3 of 3) + [08: Exercises](chapters/chapter-38-extra-skills/08-exercises.md) (part 1 of 3)
- [ ] **Day 954** · [08: Exercises](chapters/chapter-38-extra-skills/08-exercises.md) (part 2 of 3)
- [ ] **Day 955** · [08: Exercises](chapters/chapter-38-extra-skills/08-exercises.md) (part 3 of 3) + [09: Solutions](chapters/chapter-38-extra-skills/09-solutions.md)
- [ ] **Day 956** · [10: Interview Questions](chapters/chapter-38-extra-skills/10-interview-questions.md)
- [ ] **Day 957** · [11: Practice Plan and Checklist](chapters/chapter-38-extra-skills/11-practice-plan-and-checklist.md)

---

🎉 **Day 957: course complete.** Go back to the [Interview Playbook](chapters/chapter-29-interview-playbook/README.md) before each interview.
