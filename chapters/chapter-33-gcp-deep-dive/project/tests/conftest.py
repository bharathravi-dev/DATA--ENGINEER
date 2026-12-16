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
def emulators():
    missing = [n for n, p in (("pubsub", 8085), ("bigtable", 8086), ("storage", 9023)) if not _up(p)]
    if missing:
        pytest.skip(f"emulators not running ({', '.join(missing)}): ./emulators.sh up")
