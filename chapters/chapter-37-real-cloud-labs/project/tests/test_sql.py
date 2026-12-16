import pytest

from tools import check_sql


@pytest.fixture(scope="module")
def ref():
    from common.reference import build_reference, connect
    return build_reference(connect())


@pytest.mark.parametrize("platform", list(check_sql.PLATFORMS))
def test_platform_matches_reference(platform, ref):
    res = check_sql.check(platform, ref)
    assert set(res) == {"silver.orders", "gold.daily_city", "gold.top_restaurants"}
    assert all(not problems for problems in res.values()), res


def test_common_mistakes_are_caught(ref):
    res = check_sql.check("fabric", ref, file="fixtures/common_mistakes_tsql.sql")
    assert all(res.values()), "every mistake should produce a DIFF"


def test_reference_rules(ref):
    silver = ref["silver.orders"]
    assert silver.order_id.is_unique
    # late events and duplicates exist in raw, yet silver has exactly one row per order
    assert len(silver) == 21000
    gold = ref["gold.daily_city"]
    assert len(gold) == 7 * 5
    assert (gold.delivered <= gold.orders).all()
