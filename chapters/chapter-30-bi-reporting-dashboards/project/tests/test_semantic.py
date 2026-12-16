import pytest

from build_gold import connect
from semantic import Layer, MetricError

L = Layer()
CON = connect()


def one(sql):
    return CON.execute(sql).fetchone()[0]


def test_net_revenue_is_delivered_only():
    got = float(L.query(["net_revenue"], con=CON).net_revenue[0])
    assert got == pytest.approx(float(one("SELECT SUM(amount) FROM fct_orders WHERE status = 'delivered'")))
    gross = float(L.query(["gross_order_value"], con=CON).gross_order_value[0])
    assert gross > got   # cancelled + refunded make the difference


def test_ratio_is_computed_after_aggregation_not_averaged():
    by_city = L.query(["net_revenue", "delivered_orders", "aov"], by=["city"], con=CON)
    total_aov = float(L.query(["aov"], con=CON).aov[0])
    naive_avg_of_ratios = by_city.aov.mean()
    true = float(by_city.net_revenue.sum() / by_city.delivered_orders.sum())
    assert total_aov == pytest.approx(true, abs=1e-3)
    assert abs(naive_avg_of_ratios - true) > 0.01   # averaging the city AOVs is wrong


def test_filters_and_dimensions():
    pune = L.query(["orders"], by=["week"], filters={"city": "Pune"}, con=CON)
    hand = one("""SELECT COUNT(*) FROM fct_orders JOIN dim_restaurant USING (restaurant_key)
                  WHERE city = 'Pune' AND status <> 'cancelled'""")
    assert int(pune.orders.sum()) == hand


def test_cross_entity_query_joins_on_dimension():
    df = L.query(["net_revenue", "conversion_rate"], by=["month"], con=CON)
    assert len(df) == 3 and df.conversion_rate.between(0, 1).all()


def test_bad_requests_are_rejected():
    with pytest.raises(MetricError):
        L.compile(["profit"])
    with pytest.raises(MetricError):
        L.compile(["net_revenue"], by=["platform"])      # platform belongs to sessions, not orders
    with pytest.raises(MetricError):
        L.compile(["sessions"], filters={"cuisine": "Pizza"})


def test_filter_values_are_escaped():
    sql = L.compile(["orders"], filters={"city": "Pune' OR '1'='1"})
    assert "'Pune'' OR ''1''=''1'" in sql
    assert int(CON.execute(sql).df().orders[0]) == 0


def test_dax_lab_matches_semantic_layer():
    import lab_05_dax_equivalents as lab
    got = dict(lab.main())
    day = L.query(["net_revenue", "aov"], by=["day"], filters={"city": "Pune"}, con=CON)
    row = day[day.day.astype(str) == lab.CTX["day"]].iloc[0]
    assert got["Net Revenue"] == pytest.approx(float(row.net_revenue))
    assert got["AOV"] == pytest.approx(float(row.aov), abs=1e-3)
