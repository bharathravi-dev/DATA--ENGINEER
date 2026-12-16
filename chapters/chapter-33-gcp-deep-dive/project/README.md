# Chapter 33 project: GCP labs on emulators + real GCP scripts

## Run
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./run_local.sh            # emulators up, data, labs 02-08, mini project, solutions, tests (~2 min)
./emulators.sh down       # when finished
```
Needs Docker (set `DOCKER="sudo docker"` if your user can't run docker directly). Expected last lines: `all checks pass: True`, `Summary: 6 of 6 exercises check out`, `9 passed`. The first Beam run may download Beam's Prism runner binary.

## Layout
| Path | What |
|---|---|
| `emulators.sh` | Pub/Sub (:8085) and Bigtable (:8086) from `gcr.io/google.com/cloudsdktool/google-cloud-cli:emulators`; Cloud Storage (:9023) from `gcp-storage-emulator` |
| `common.py` | Emulator env vars, `make_data()` (1,028 FoodRun orders with nested items), `bq()` to run BigQuery SQL on DuckDB via sqlglot |
| `labs/lab_02_gcs.py` | Landing layout, rerun safety, lifecycle rules and their saving |
| `labs/lab_03_bigquery_sql.py` | UNNEST, correlated UNNEST, QUALIFY, MERGE, ARRAY_AGG(STRUCT); checked against Python |
| `labs/lab_04_bq_cost.py` | Bytes billed by BigQuery's rules for 5 queries; on-demand vs editions break-even |
| `labs/lab_05_pubsub.py` | Fan-out, filters, ordering keys, redelivery, dead-letter topic |
| `labs/lab_06_beam_batch.py` | Beam batch with a dead-letter side output; checked against pandas |
| `labs/lab_07_beam_streaming_windows.py` | TestStream: windows, watermark, ON_TIME/LATE panes, dropped data |
| `labs/lab_08_bigtable.py` | Row-key design, prefix scans, hotspotting |
| `mini_project/foodrun_on_gcp.py` | Pub/Sub → GCS → load → MERGE → mart, with duplicates, poison messages, late refunds and a consumer crash |
| `solutions/solutions.py` | Exercises 1–6 |
| `tests/` | 9 pytest tests (emulator tests skip if emulators are down) |
| `gcp_real/` | gcloud, bq, BigQuery SQL and Terraform for a real project (**not run here**) |

## Limits of the local setup
| Real GCP | Here |
|---|---|
| BigQuery | DuckDB running BigQuery SQL translated by sqlglot. Most syntax works; a few features don't (e.g. `LIMIT` inside `ARRAY_AGG`, partitioning DDL, row access policies) |
| GCS preconditions (`if_generation_match`) | Ignored by the emulator |
| Pub/Sub exactly-once delivery, schemas, BigQuery subscriptions | Not in the emulator; covered in lessons and `gcp_real/` |
| Dataflow autoscaling, Streaming Engine | DirectRunner runs on one machine |
