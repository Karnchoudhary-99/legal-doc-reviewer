"""Tests for the termination check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.termination import (
    check_termination,
    render_termination_json,
    render_termination_markdown,
    termination_to_dict,
)

FIXTURES = Path(__file__).parent / "fixtures" / "termination"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_complete_terms_are_clean():
    report = check_termination(_fixture("complete.txt"))
    assert report.kind == "present"
    assert report.checked is True
    assert report.convenience == "either"
    assert report.convenience_notice_days == 90
    assert report.cause is True
    assert report.cure_days == 30
    assert report.immediate is False
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_one_sided_convenience_is_one_issue():
    report = check_termination(_fixture("one-sided.txt"))
    assert report.kind == "present"
    assert report.convenience == "one"
    assert report.convenience_notice_days == 30
    assert [issue.kind for issue in report.issues] == ["one_sided_convenience"]


def test_short_cure_is_one_issue():
    report = check_termination(_fixture("short-cure.txt"))
    assert report.kind == "present"
    assert report.cause is True
    assert report.cure_days == 7
    assert [issue.kind for issue in report.issues] == ["short_cure"]
    assert "7 days" in report.issues[0].message


def test_immediate_termination_without_cure_is_one_issue():
    report = check_termination(_fixture("immediate.txt"))
    assert report.kind == "present"
    assert report.cause is True
    assert report.immediate is True
    assert report.cure_days is None
    assert [issue.kind for issue in report.issues] == ["immediate_no_cure"]


def test_silent_contract_reports_no_clause():
    report = check_termination(_fixture("silent.txt"))
    assert report.kind == "silent"
    assert report.checked is False
    assert report.issues == ()


def test_body_topic_without_heading_counts():
    report = check_termination(_fixture("body-topic.txt"))
    assert report.kind == "present"
    assert report.convenience == "either"
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_passing_mention_does_not_count():
    report = check_termination(_fixture("passing-mention.txt"))
    assert report.kind == "silent"
    assert report.issues == ()


def test_json_round_trip():
    report = check_termination(_fixture("short-cure.txt"))
    data = json.loads(render_termination_json(report))
    assert data == termination_to_dict(report)
    assert data["kind"] == "present"
    assert data["cure_days"] == 7
    assert [issue["kind"] for issue in data["issues"]] == ["short_cure"]


def test_markdown_renders_issues():
    report = check_termination(_fixture("one-sided.txt"))
    text = render_termination_markdown(report, "one-sided.txt")
    assert "Termination: **Termination clause present**" in text
    assert "- **Termination for convenience:** One party only" in text
    assert "[one_sided_convenience]" in text


def test_markdown_silent_contract():
    report = check_termination(_fixture("silent.txt"))
    text = render_termination_markdown(report, "silent.txt")
    assert "Termination: **No termination clause**" in text
    assert "No termination clause found" in text
