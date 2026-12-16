import socket
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _up(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("localhost", port)) == 0


@pytest.fixture
def stack():
    missing = [n for n, p in (("azurite", 10000), ("eventhubs", 5672), ("kusto", 8080), ("sqlserver", 1433)) if not _up(p)]
    if missing:
        pytest.skip(f"stack not running ({', '.join(missing)}): infra/up.sh")
