# orders-etl: Chapter 2 Mini Project

A small, production-style ETL pipeline in plain Python (standard library only).

**messy `orders.csv` + nested `customers.json` → validate & quarantine → idempotent load into SQLite → run summary**

The full walkthrough is in [../18-mini-project-etl.md](../18-mini-project-etl.md).

## Quick start
```bash
cd chapters/chapter-02-python/project
python3 -m etl.pipeline --config config.json            # run
python3 -m etl.pipeline --config config.json --dry-run  # validate only
python3 -m pytest -v                                    # 25 tests (pip install pytest first)
```

## Layout
```
project/
├── config.json          # paths are relative to this file; ETL_* env vars override values
├── pyproject.toml
├── etl/
│   ├── config.py        # PipelineConfig dataclass + validation
│   ├── extract.py       # CSV generator, JSON flattening
│   ├── transform.py     # pure validation/cleaning/dedupe logic
│   ├── load.py          # SQLite upserts, quality checks, rejects CSV, atomic summary
│   └── pipeline.py      # orchestration, logging, CLI, exit codes
└── tests/
    ├── conftest.py      # temp-workspace fixtures
    ├── test_transform.py
    └── test_pipeline.py
```

## Outputs (`output/`, gitignored)
| File | Contents |
|---|---|
| `warehouse.db` | `customers` and `orders` tables |
| `rejects.csv` | Quarantined rows with the reasons |
| `run_summary.json` | Counts, status, duration, run id |

## Exit codes
`0` success · `1` data quality failure or crash · `2` configuration error
