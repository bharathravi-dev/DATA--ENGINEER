import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("metrics", "gold", "dashboard", "reports", "perf", "labs"):
    sys.path.insert(0, str(ROOT / p))

import build_gold  # noqa: E402

if not build_gold.DB.exists():
    build_gold.build()
