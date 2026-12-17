# Chapter 25 project: architecture patterns, runnable

Everything runs locally with Python in seconds: DuckDB, pandas, delta-rs (`deltalake`), pyiceberg with a SQLite catalog, and PyYAML. There's no Spark, Docker or cloud. Tested on 2026-12-15 with Python 3.13 and the versions in `requirements.txt`.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./run_labs.sh      # 11 labs -> results/labs/*.txt (about 30 s)
./run_local.sh     # 9 tests, mini project, checked solutions -> results/
```

Timings in the lab outputs vary from run to run and machine to machine. The ratios and the correctness checks don't.

## Layout

| Path | What |
|---|---|
| `common.py` | Deterministic FoodRun order-event log, and the agreed net-revenue definition |
| `labs/lab_01 … lab_11` | One lab per lesson (01–11) |
| `decide.py` | Weighted decision matrix with hard minimums and a ±30% robustness check |
| `adr.py` | ADR tool: `new`, `lint`, `supersede`, `index` |
| `mesh_policy.py` | Federated governance checks for data product descriptors |
| `semantic.py` + `semantic/metrics.yaml` | Minimal semantic layer: metric requests → SQL |
| `contract.py` + `contracts/` | Contract validation, version diff and producer CI gate |
| `decisions/` | 4 FoodRun decision matrices (scores are judgement, edit them) |
| `adrs/` | 4 FoodRun ADRs plus a generated index |
| `products/` | 4 data product descriptors (one deliberately broken) |
| `mini_project.py` | The decision pack (lesson 12) → `results/decision_pack.md` |
| `tests/` | 9 pytest checks |
| `solutions/solutions.py` | Checked solutions for exercises 1, 3, 5, 8, 9, 10, 13, 14 |

## Not run here
- **Apache Hudi:** it has no lightweight Python writer. Use Spark with the Hudi bundle to try it.
- **Delta Sharing:** it needs a sharing server.
- **ClickHouse, Druid and Pinot:** lab 06 reproduces their main technique (rollups and sketches) in DuckDB instead.
- **Prices in lab 07:** they are illustrative. ⚠️ VERIFY with real quotes.
