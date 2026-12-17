"""Chapter 28 tests: the architect's tools behave as the lessons say."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import diagrams
from tools.cost_model import TIERS, monthly
from tools.design_doc import lint
from tools.estimate import critical_path, schedule_with_people
from tools.plain_language import stats
from tools.requirements_lint import lint as lint_req
from tools.review import review_code


def test_requirement_needs_numbers_for_every_dimension():
    good = dict(ask="x", users="5 analysts", freshness="daily by 07:00", correctness="exact, 0 differences",
                volume="1M rows/day", budget="200 USD/month")
    assert lint_req(good) == []
    kinds = [k for k, _ in lint_req(dict(ask="a real-time view", users="ops"))]
    assert kinds.count("missing") == 4 and "no number" in kinds and "vague" in kinds


def test_diagram_check_and_quoted_labels():
    m = diagrams.load(ROOT / "models/foodrun_platform.yaml")
    assert diagrams.check(m) == []
    assert '-->|"order changes (CDC)"|' in diagrams.context(m)      # brackets break unquoted Mermaid labels
    assert len(diagrams.check(diagrams.load(ROOT / "models/foodrun_platform_draft.yaml"))) == 8


def test_design_doc_lint():
    assert lint((ROOT / "docs/finance_revenue_design.md").read_text()) == []
    kinds = {k for k, _ in lint((ROOT / "docs/weak_design.md").read_text())}
    assert {"missing section", "one option", "vague word", "big-bang rollout"} <= kinds


def test_plain_language_scores_plain_text_higher():
    plain, jargon = stats("We will send the report every morning. It costs little."), \
        stats("An idempotent micro-batch pipeline lowers end-to-end latency via CDC.")
    assert plain["flesch"] > jargon["flesch"] and jargon["jargon"] and not plain["jargon"]


def test_schedule_with_people():
    tasks = {"a": {"deps": []}, "b": {"deps": []}, "c": {"deps": ["a", "b"]}}
    d = {"a": 3, "b": 5, "c": 2}
    assert critical_path(tasks, d) == (["b", "c"], 7)
    assert schedule_with_people(tasks, d, 1) == 10 and schedule_with_people(tasks, d, 2) == 7


def test_review_puts_blocking_first():
    f = review_code('KEY = "x"\ndf.to_sql("t", con, if_exists="append")\nSELECT * FROM t\n', "pr.py")
    assert [x["severity"] for x in f][:2] == ["blocking", "blocking"]


def test_unit_cost_falls_with_volume():
    per_k = [sum(monthly(t).values()) / (t["orders"] * 30 / 1000) for t in TIERS]
    assert per_k == sorted(per_k, reverse=True)


def test_mini_project_doc_passes_its_own_checks():
    r = subprocess.run([sys.executable, "mini_project.py"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-500:]
