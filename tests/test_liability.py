"""Tests for the liability cap check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.liability import (
    check_liability,
    liability_to_dict,
    render_liability_json,
    render_liability_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "liability"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_complete_cap_is_clean():
    report = check_liability(_fixture("complete.txt"))
    assert report.kind == "capped"
    assert report.checked is True
    assert report.cap_months == 12.0
    assert report.cap_basis == "fees paid in the twelve months"
    assert report.consequential_waiver is True
    assert report.one_sided is False
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_uncapped_liability_is_one_issue():
    report = check_liability(_fixture("uncapped.txt"))
    assert report.kind == "uncapped"
    assert report.cap_months is None
    assert [issue.kind for issue in report.issues] == ["uncapped"]


def test_low_cap_is_one_issue():
    report = check_liability(_fixture("low-cap.txt"))
    assert report.kind == "capped"
    assert report.cap_months == 1.0
    assert [issue.kind for issue in report.issues] == ["low_cap"]
    assert "1 month(s)" in report.issues[0].message


def test_one_sided_cap_is_one_issue():
    report = check_liability(_fixture("one-sided.txt"))
    assert report.kind == "capped"
    assert report.cap_months == 12.0
    assert report.one_sided is True
    assert [issue.kind for issue in report.issues] == ["one_sided_cap"]


def test_silent_contract_reports_no_clause():
    report = check_liability(_fixture("silent.txt"))
    assert report.kind == "silent"
    assert report.checked is False
    assert report.issues == ()


def test_body_topic_without_heading_counts():
    report = check_liability(_fixture("body-topic.txt"))
    assert report.kind == "capped"
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_passing_mention_does_not_count():
    report = check_liability(_fixture("passing-mention.txt"))
    assert report.kind == "silent"
    assert report.issues == ()


def test_json_round_trip():
    report = check_liability(_fixture("one-sided.txt"))
    data = json.loads(render_liability_json(report))
    assert data == liability_to_dict(report)
    assert data["kind"] == "capped"
    assert data["one_sided"] is True
    assert [issue["kind"] for issue in data["issues"]] == ["one_sided_cap"]


def test_markdown_renders_issues():
    report = check_liability(_fixture("uncapped.txt"))
    text = render_liability_markdown(report, "uncapped.txt")
    assert "Liability: **Liability uncapped**" in text
    assert "[uncapped]" in text


def test_markdown_silent_contract():
    report = check_liability(_fixture("silent.txt"))
    text = render_liability_markdown(report, "silent.txt")
    assert "Liability: **No liability clause**" in text
    assert "No liability clause found" in text
