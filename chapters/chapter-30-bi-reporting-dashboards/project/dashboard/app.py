"""FoodRun dashboard as a Streamlit app, with row-level security.

    streamlit run dashboard/app.py
    # then open http://localhost:8501 . Pick a viewer in the sidebar to see RLS in action.

Same semantic layer as the HTML dashboard and the reports. In a real deployment
the viewer comes from single sign-on (the request's authenticated user), never
from a dropdown; the dropdown is here so you can try each role.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "metrics"), str(ROOT / "gold"), str(ROOT / "dashboard")]
from build_gold import connect  # noqa: E402
from rls import ACCESS, allowed_cities, apply_rls  # noqa: E402
from semantic import Layer  # noqa: E402

st.set_page_config(page_title="FoodRun dashboard", layout="wide")


@st.cache_resource
def resources():
    return connect(), Layer()


@st.cache_data(ttl=600)   # results cached for 10 minutes: the second viewer gets an instant page
def run(metrics: tuple, by: tuple, filters_items: tuple) -> pd.DataFrame:
    con, layer = resources()
    return layer.query(list(metrics), by=list(by), filters=dict(filters_items) or None, con=con)


viewer = st.sidebar.selectbox("Viewing as", list(ACCESS))
cities = allowed_cities(viewer)
city = st.sidebar.selectbox("City", ["All allowed"] + cities)
chosen = cities if city == "All allowed" else [city]
filters = apply_rls(viewer, {"city": chosen})

st.title("FoodRun dashboard")
st.caption(f"{viewer} can see: {', '.join(cities)}. Numbers come from metrics/metrics.yml.")

kpi = run(("net_revenue", "orders", "aov", "cancellation_rate"), (), tuple((k, tuple(v)) for k, v in filters.items()))
c1, c2, c3, c4 = st.columns(4)
c1.metric("Net revenue", f"₹{kpi.net_revenue[0]:,.0f}")
c2.metric("Orders", f"{kpi.orders[0]:,}")
c3.metric("Average order value", f"₹{kpi.aov[0]:,.0f}")
c4.metric("Cancellation rate", f"{kpi.cancellation_rate[0] * 100:.1f}%")

daily = run(("net_revenue",), ("day",), tuple((k, tuple(v)) for k, v in filters.items()))
st.subheader("Daily net revenue (INR)")
st.line_chart(daily.set_index("day")["net_revenue"])

by_city = run(("net_revenue", "orders"), ("city",), tuple((k, tuple(v)) for k, v in filters.items()))
st.subheader("By city")
st.dataframe(by_city, hide_index=True)
