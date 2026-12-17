import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("PYARROW_IGNORE_TIMEZONE", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(scope="session")
def spark():
    from common import get_spark
    s = get_spark("ch12-tests", cores=2)
    yield s
    s.stop()


@pytest.fixture
def api():
    from api.mock_partner_api import PartnerAPI, PartnerData
    a = PartnerAPI(data=PartnerData(n_restaurants=300, seed=3), rate=1000).start()
    yield a
    a.stop()
