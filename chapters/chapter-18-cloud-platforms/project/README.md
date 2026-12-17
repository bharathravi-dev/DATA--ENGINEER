# Chapter 18 project: cloud platforms on local emulators

Labs and the mini project for [Chapter 18](../README.md).

```
project/
  emulators.sh start|stop|status   moto server (AWS, :5000) and Azurite (Azure Blob, :10000)
  common.py                 clients for the emulators, FoodRun sample data, seed_curated()
  iam_eval.py               small IAM policy evaluator (explicit deny > allow > implicit deny)
  adf_runner.py             small interpreter for the ADF pipeline JSON in adf/
  adf/                      pl_copy_city_orders.json (Lookup + ForEach + Copy), tr_daily_0200.json (schedule trigger)
  functions/                Lambda handlers: orders_stream_handler.py (Kinesis), landing_handler.py (S3 events) + its IAM policy
  labs/lab_02..11_*.py      labs numbered by lesson (02-07, 11)
  mini_project.py           landing-to-curated pipeline, verified, plus Azure copy
  tests/                    7 pytest tests (moto in-process: no emulator needed)
  solutions/solutions.py    checks for exercises 5, 9, 13, 19
  results/                  outputs from 2026-12-15
  work/                     emulator logs and Azurite data (git-ignored)
```
Tested with moto 5.2.7, boto3 1.45, azure-storage-blob 12.31.1, Azurite 3.38.0, pyarrow 26, Python 3.13.

The fake AWS credentials in `common.py` (`testing`) and the Azurite account key are public emulator values; they don't work against real clouds. Never put real keys in code.

If Azurite is installed locally instead of via npx: `AZURITE_BIN=/path/to/node_modules/.bin/azurite ./emulators.sh start`.
