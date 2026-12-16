"""Every SQL answer must match its independent pandas reference."""
import pytest

from common import connect, frames, same
from problems import PROBLEMS, two_proportion_z

CON = connect()
F = frames()


@pytest.mark.parametrize("p", PROBLEMS, ids=[p.pid for p in PROBLEMS])
def test_sql_matches_pandas(p):
    got = CON.execute(p.sql).df()
    want = p.ref(F)
    assert len(got) > 0, "query returned no rows"
    assert same(got, want), f"{p.pid} differs\nSQL:\n{got.head()}\npandas:\n{want.head()}"


def test_z_test_known_values():
    # 200/1000 vs 250/1000: z about 2.68, p about 0.007
    z, pval = two_proportion_z(200, 1000, 250, 1000)
    assert round(z, 2) == 2.68 and round(pval, 3) == 0.007
