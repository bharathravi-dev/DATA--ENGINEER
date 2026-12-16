import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "aws" / "scripts"))


@pytest.fixture(scope="session", autouse=True)
def data():
    """Generate the default FoodRun data once if it is missing."""
    from common.generate_data import write
    if not (ROOT / "data" / "raw" / "order_events").exists():
        write(ROOT / "data", 7, 3000)
    return ROOT / "data"
