"""Run the Streamlit app headless and check what each viewer sees."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "dashboard" / "app.py")


def run_as(viewer: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.sidebar.selectbox[0].set_value(viewer).run()
    assert not at.exception
    return at


def test_ceo_sees_all_cities():
    at = run_as("ceo@foodrun.example")
    assert sorted(at.dataframe[0].value.city) == ["Bengaluru", "Chennai", "Hyderabad", "Pune"]


def test_pune_manager_sees_only_pune():
    at = run_as("pune.manager@foodrun.example")
    assert list(at.dataframe[0].value.city) == ["Pune"]


def test_new_joiner_sees_nothing():
    at = run_as("new.joiner@foodrun.example")
    assert len(at.dataframe[0].value) == 0
