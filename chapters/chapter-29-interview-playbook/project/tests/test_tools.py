"""The question index, the take-home grader and the mock-loop generator."""
from pathlib import Path

import grade_takehome as g
import mock_loop
import question_index as qi

ROOT = Path(__file__).resolve().parents[1]


def test_index_finds_hundreds_of_questions():
    qs = qi.scan()
    assert len(qs) > 900
    assert {q.chapter for q in qs} >= set(range(1, 29)) - {5} or len({q.chapter for q in qs}) >= 25


def test_index_strips_inline_answers():
    assert not any("**" in q.text for q in qi.scan())


def test_index_links_work_from_chapter_29():
    got = qi.relink("see [01](01-snowflake.md), [Q2](#q2) and [Ch 18](../chapter-18-x/README.md)",
                    "chapter-17-dbt-cloud-warehouses", "14-interview-questions.md")
    assert got == ("see [01](../chapter-17-dbt-cloud-warehouses/01-snowflake.md), "
                   "[Q2](../chapter-17-dbt-cloud-warehouses/14-interview-questions.md#q2) and [Ch 18](../chapter-18-x/README.md)")

def test_grader_template_full_marks():
    assert sum(i.got for i in g.grade(ROOT / "takehome" / "template")) == 100


def test_grader_bad_example_fails_and_finds_secret():
    items = {i.name: i for i in g.grade(ROOT / "takehome" / "bad_example", run_tests=False)}
    assert items["No hard-coded secrets"].got == 0
    assert sum(i.got for i in items.values()) < 30


def test_mock_loop_shapes():
    product = mock_loop.build("product", "senior", seed=1)
    service = mock_loop.build("service", "mid", seed=1)
    assert product.count("## Round") == 7 and "System design" in product
    assert service.count("## Round") == 5 and "HR" in service
    assert mock_loop.build("product", "senior", seed=1) == product  # seeded = repeatable


def test_every_flawed_ai_answer_is_detected():
    import ai_review
    from common import connect, frames
    con, f = connect(), frames()
    for key in ai_review.FLAWED:
        ok, _ = ai_review.check(key, con, f)
        assert not ok, f"{key} unexpectedly matches the reference"
