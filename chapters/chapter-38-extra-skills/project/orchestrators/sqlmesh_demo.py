"""SQLMesh: plan, apply, then change a model and see how SQLMesh classifies the change.

    python orchestrators/sqlmesh_demo.py
The equivalent CLI: `cd orchestrators/sqlmesh_project && sqlmesh plan` then `sqlmesh plan dev`.
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from common.data import write  # noqa: E402


def run() -> dict:
    from sqlmesh import Context
    write(1_000_000)
    with tempfile.TemporaryDirectory() as tmp:
        proj = Path(tmp) / "p"
        shutil.copytree(Path(__file__).parent / "sqlmesh_project", proj)
        cfg = (proj / "config.yaml").read_text()
        cfg = cfg.replace("../../data/foodrun_mesh.duckdb", str(Path(tmp) / "foodrun_mesh.duckdb"))
        cfg = cfg.replace("../../data/orders_1000000.parquet", str(ROOT / "data" / "orders_1000000.parquet"))
        (proj / "config.yaml").write_text(cfg)

        ctx = Context(paths=str(proj))
        plan = ctx.plan(auto_apply=True, no_prompts=True)  # prod: every complete day up to now
        new = sorted(s.name.split(".")[-1].strip('"') for s in plan.new_snapshots)
        daily = ctx.fetchdf("SELECT COUNT(*) AS n, MIN(day) AS lo, MAX(day) AS hi FROM foodrun.daily_city")
        print(f"sqlmesh prod plan: new models {new}; daily_city rows={int(daily.n[0])} days {daily.lo[0].date()}..{daily.hi[0].date()}")

        # A non-breaking change: add a column. A breaking change: change the filter.
        m = proj / "models" / "daily_city.sql"
        m.write_text(m.read_text().replace("ROUND(SUM(amount), 2) AS revenue",
                                           "ROUND(SUM(amount), 2) AS revenue, ROUND(AVG(delivery_min), 1) AS avg_min"))
        t = proj / "models" / "top_restaurants.sql"
        t.write_text(t.read_text().replace("WHERE status = 'delivered'", "WHERE status IN ('delivered', 'in_flight')"))
        ctx = Context(paths=str(proj))
        dev = ctx.plan("dev", no_prompts=True, auto_apply=True, end="2026-12-15")
        kinds = {s.name.split(".")[-1].strip('"'): s.change_category.name for s in dev.new_snapshots if s.change_category}
        print(f"sqlmesh dev plan: change categories {kinds}")
        return {"new": new, "daily_rows": int(daily.n[0]), "categories": kinds}


if __name__ == "__main__":
    run()
