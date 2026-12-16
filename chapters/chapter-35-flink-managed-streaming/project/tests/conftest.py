import sys
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "labs"))


@pytest.fixture(scope="session")
def stack():
    """Skip stack-dependent tests unless Kafka, Flink and Postgres are up (infra/up.sh)."""
    try:
        urllib.request.urlopen("http://localhost:8081/overview", timeout=3)
        from confluent_kafka.admin import AdminClient
        AdminClient({"bootstrap.servers": "localhost:9092"}).list_topics(timeout=5)
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"stack not running: {e}")
    return True
