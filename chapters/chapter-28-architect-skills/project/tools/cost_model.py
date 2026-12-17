"""Cost model for FoodRun's platform at four scales (mini project, lesson 10).

Unit prices are illustrative list-price-style placeholders, kept in one dict so you can replace them with
your provider's current prices. ⚠️ VERIFY before using any number outside this course.
"""
PRICES = {
    "storage_gb_month": 0.023,      # object storage, standard tier
    "compute_worker_hour": 0.20,    # one 4-vCPU/16-GB worker incl. platform fee
    "kafka_broker_hour": 0.21,      # managed broker, small
    "warehouse_hour": 2.80,         # small serverless SQL warehouse while running
    "postgres_month": 60.0,         # small managed Postgres (the 1k tier's whole 'platform')
}
EVENTS_PER_ORDER = {"order": 3, "rider_ping": 60, "app_click": 25}
BYTES_PER_EVENT = {"order": 600, "rider_ping": 120, "app_click": 250}
COMPRESSION = 6          # measured 5-7x in Ch 26 lab 01
LAYER_COPIES = 2.5       # Bronze + Silver + a small Gold, plus time travel
RETENTION_DAYS = 365

TIERS = [
    dict(orders=1_000, name="1k/day: start-up", arch="Postgres + nightly SQL + a BI tool. No lake, no Kafka.",
         streaming=False, kafka_brokers=0, warehouse_hours_day=0, batch_worker_hours_day=0, lake=False),
    dict(orders=100_000, name="100k/day: first data team", arch="Managed lakehouse, nightly batch (dbt), BI on a SQL warehouse.",
         streaming=False, kafka_brokers=0, warehouse_hours_day=6, batch_worker_hours_day=4, lake=True),
    dict(orders=1_000_000, name="1M/day: city ops goes live",
         arch="+ CDC and Kafka, a 1-minute micro-batch stream for the ops dashboard, Airflow, catalog.",
         streaming=True, kafka_brokers=3, warehouse_hours_day=12, batch_worker_hours_day=16, stream_workers=4, lake=True),
    dict(orders=10_000_000, name="10M/day: national scale",
         arch="+ more partitions, autoscaling streams, clustering, reserved capacity, a platform team.",
         streaming=True, kafka_brokers=6, warehouse_hours_day=18, batch_worker_hours_day=120, stream_workers=16, lake=True),
]


def storage_gb(orders):
    raw = sum(orders * EVENTS_PER_ORDER[k] * BYTES_PER_EVENT[k] for k in EVENTS_PER_ORDER) / 1e9
    return raw / COMPRESSION * LAYER_COPIES * RETENTION_DAYS, raw


def monthly(t, prices=PRICES):
    if not t["lake"]:
        return {"Postgres": prices["postgres_month"], "BI tool (seats)": 50.0}
    gb, _ = storage_gb(t["orders"])
    c = {
        "storage (1 year, all layers)": gb * prices["storage_gb_month"],
        "batch compute": t["batch_worker_hours_day"] * 30 * prices["compute_worker_hour"],
        "SQL warehouse": t["warehouse_hours_day"] * 30 * prices["warehouse_hour"],
    }
    if t["streaming"]:
        c["stream compute (24x7)"] = t["stream_workers"] * 24 * 30 * prices["compute_worker_hour"]
        c["Kafka"] = t["kafka_brokers"] * 24 * 30 * prices["kafka_broker_hour"]
    return c
