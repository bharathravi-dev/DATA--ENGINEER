# Chapter 26 project: non-functional requirements, measured

Everything runs locally in seconds with Python. It uses DuckDB, pandas, pyarrow, delta-rs, cryptography and PyYAML. There is no cloud account, Docker or Spark. Tested on 2026-12-15 with Python 3.13 and the versions in `requirements.txt`.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./run_labs.sh      # 10 labs -> results/labs/*.txt (about 30 s)
./run_local.sh     # 9 tests, NFR scorecard, checked solutions -> results/
```

Timings vary between machines and runs. The correctness checks and ratios don't.

## Layout

| Path | What |
|---|---|
| `common.py` | FoodRun event generator (same as Ch 25) and a bytes formatter |
| `labs/lab_01 … lab_10` | Capacity, layout, SLOs, idempotency, DR, DLQ, access and audit, network/encryption/secrets, unit economics, cost levers |
| `nfr.py` | The calculators from the lessons, used by the scorecard and tests |
| `nfr_spec.yaml` | FoodRun's NFR targets and evidence |
| `security/bucket_policies.json` | Bucket policies the scorecard lints |
| `mini_project.py` | Writes `results/nfr_scorecard.md`; add `--strict` to fail on any FAIL |
| `tests/` | 9 pytest checks |
| `solutions/solutions.py` | Checked solutions for exercises 1, 2, 5, 7, 9, 11, 13, 14, 16, 17 |

## Not run here
- **Real cloud resources:** private endpoints, KMS, cloud budgets and cluster policies. The labs model or lint them.
- **Concurrent Delta writers on cloud storage:** these need a commit coordinator. The labs write sequentially.
- **Prices:** every price is an illustrative ratio. ⚠️ VERIFY against your provider's current pricing.
