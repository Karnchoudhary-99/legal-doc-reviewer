"""Tests for the governing law and disputes check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.disputes import (
    check_disputes,
    disputes_to_dict,
    render_disputes_json,
    render_disputes_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "disputes"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_complete_terms_are_clean():
    report = check_disputes(_fixture("complete.txt"))
    assert report.kind == "present"
    assert report.checked is True
    assert report.governing_law == "Delaware"
    assert report.mechanism == "arbitration"
    assert report.arbitration_seat == "London"
    assert report.arbitration_rules == ("ICC",)
    assert report.jury_waiver is False
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_arbitration_without_seat_is_one_issue():
    report = check_disputes(_fixture("no-seat.txt"))
    assert report.kind == "present"
    assert report.mechanism == "arbitration"
    assert report.arbitration_seat is None
    assert [issue.kind for issue in report.issues] == ["arbitration_no_seat"]


def test_arbitration_without_rules_is_one_issue():
    report = check_disputes(_fixture("no-rules.txt"))
    assert report.kind == "present"
    assert report.arbitration_rules == ()
    assert [issue.kind for issue in report.issues] == ["arbitration_no_rules"]


def test_jury_waiver_is_one_issue():
    report = check_disputes(_fixture("jury-waiver.txt"))
    assert report.kind == "present"
    assert report.mechanism == "litigation"
    assert report.jury_waiver is True
    assert [issue.kind for issue in report.issues] == ["jury_waiver"]


def test_disputes_without_governing_law_is_one_issue():
    report = check_disputes(_fixture("no-law.txt"))
    assert report.kind == "present"
    assert report.governing_law is None
    assert [issue.kind for issue in report.issues] == ["no_governing_law"]


def test_silent_contract_reports_no_clause():
    report = check_disputes(_fixture("silent.txt"))
    assert report.kind == "silent"
    assert report.checked is False
    assert report.issues == ()


def test_body_topic_without_heading_counts():
    report = check_disputes(_fixture("body-topic.txt"))
    assert report.kind == "present"
    assert report.governing_law == "Delaware"
    assert report.mechanism == "unstated"
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_passing_mention_does_not_count():
    report = check_disputes(_fixture("passing-mention.txt"))
    assert report.kind == "silent"
    assert report.issues == ()


def test_json_round_trip():
    report = check_disputes(_fixture("no-seat.txt"))
    data = json.loads(render_disputes_json(report))
    assert data == disputes_to_dict(report)
    assert data["kind"] == "present"
    assert data["arbitration_seat"] is None
    assert [issue["kind"] for issue in data["issues"]] == ["arbitration_no_seat"]


def test_markdown_renders_issues():
    report = check_disputes(_fixture("no-rules.txt"))
    text = render_disputes_markdown(report, "no-rules.txt")
    assert "Disputes: **Disputes clause present**" in text
    assert "- **Governing law:** Delaware" in text
    assert "- **Mechanism:** Arbitration" in text
    assert "[arbitration_no_rules]" in text


def test_markdown_silent_contract():
    report = check_disputes(_fixture("silent.txt"))
    text = render_disputes_markdown(report, "silent.txt")
    assert "Disputes: **No disputes clause**" in text
    assert "No disputes clause found" in text
