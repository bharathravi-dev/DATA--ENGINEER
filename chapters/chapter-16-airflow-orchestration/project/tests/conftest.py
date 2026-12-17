import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dags"))          # Airflow puts the DAGs folder on sys.path; tests must too
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def dagbag():
    os.environ.setdefault("AIRFLOW__CORE__LOAD_EXAMPLES", "False")
    from airflow.models.dagbag import DagBag
    return DagBag(dag_folder=str(ROOT / "dags"))


@pytest.fixture()
def foodrun_home(tmp_path, monkeypatch):
    import foodrun_lib as lib
    monkeypatch.setattr(lib, "HOME", tmp_path)
    monkeypatch.setattr(lib, "LANDING", tmp_path / "landing")
    monkeypatch.setattr(lib, "NOTES", tmp_path / "notes")
    monkeypatch.setattr(lib, "WAREHOUSE", tmp_path / "wh.duckdb")
    return lib
