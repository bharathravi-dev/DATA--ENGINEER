import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(scope="session")
def spark():
    from common import get_spark
    s = get_spark("ch14-tests", cores=2)
    yield s
    s.stop()
