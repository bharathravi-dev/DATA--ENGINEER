# Chapter 29 project: interview practice kit

| Folder | What | Lesson |
|---|---|---|
| `data/make_data.py` | FoodRun app data: 1,500 users, ~37k events, ~2.2k orders, a 50/50 experiment | 05 |
| `analytics/problems.py` | 21 product-analytics problems: DuckDB SQL + independent pandas answer | 05 |
| `analytics/practice.py` | `list`, `prompt P05`, `check P05 my.sql`, `answer P05` | 05 |
| `analytics/ai_review.py` | Six plausible but wrong "AI" answers to debug | 09 |
| `pyspark_live/live_coding.py` | 12 PySpark live-coding answers | 07 |
| `takehome/template/` | A complete take-home submission (DuckDB, 6 tests) | 08 |
| `takehome/grade_takehome.py` | Scores any submission against the reviewer checklist | 08 |
| `mock/mock_loop.py` | Generates a timed, scored mock loop by track and level | 15 |
| `tools/question_index.py` | Builds `../12-master-question-index.md`; `drill` random questions | 12, 13 |
| `solutions/solutions.py` | Code-checked answers to exercises 1–10 | 17 |
| `tests/` | 40 tests (plus 6 inside the take-home template) | — |
| `results/` | Outputs from a run on 2026-12-15 | — |

## Install and run
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt     # PySpark needs Java 17 or newer
./run_local.sh                      # about 1 minute
```
The take-home template has its own `requirements.txt` and `Makefile`, so you can copy that folder as the start of a real take-home.
