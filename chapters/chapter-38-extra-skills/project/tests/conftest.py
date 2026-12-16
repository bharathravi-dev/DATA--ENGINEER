import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# Prefect: a private home, no analytics, quiet logs (its shutdown message otherwise hits a closed stream)
os.environ.setdefault("PREFECT_HOME", str(Path(tempfile.gettempdir()) / "prefect-ch38"))
os.environ.setdefault("PREFECT_SERVER_ANALYTICS_ENABLED", "false")
os.environ.setdefault("PREFECT_LOGGING_LEVEL", "ERROR")
os.environ.setdefault("PREFECT_LOGGING_SERVER_LEVEL", "ERROR")
