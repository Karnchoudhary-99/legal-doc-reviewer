"""Tests for the force majeure check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.force_majeure import (
    check_force_majeure,
    force_majeure_to_dict,
    render_force_majeure_json,
    render_force_majeure_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "force_majeure"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_complete_clause_is_clean():
    report = check_force_majeure(_fixture("complete.txt"))
    assert report.kind == "present"
    assert report.checked is True
    assert report.events == (
        "natural_disaster",
        "pandemic",
        "war",
        "government_action",
        "other",
    )
    assert report.notice_required is True
    assert report.notice_days == 10
    assert report.termination_right is True
    assert report.termination_threshold_days == 90
    assert report.mitigation_duty is True
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_narrow_definition_is_four_issues():
    report = check_force_majeure(_fixture("narrow.txt"))
    assert report.kind == "present"
    assert report.events == ("natural_disaster",)
    assert [issue.kind for issue in report.issues] == [
        "narrow_definition",
        "no_notice",
        "no_termination_right",
        "no_mitigation",
    ]
    assert "natural disasters" in report.issues[0].message
    assert report.issues[0].clause_index == 3


def test_no_notice_is_one_issue():
    report = check_force_majeure(_fixture("no-notice.txt"))
    assert report.kind == "present"
    assert report.notice_required is False
    assert report.notice_days is None
    assert [issue.kind for issue in report.issues] == ["no_notice"]


def test_no_termination_right_is_one_issue():
    report = check_force_majeure(_fixture("no-termination.txt"))
    assert report.kind == "present"
    assert report.termination_right is False
    assert report.termination_threshold_days is None
    assert [issue.kind for issue in report.issues] == ["no_termination_right"]


def test_no_mitigation_is_one_issue():
    report = check_force_majeure(_fixture("no-mitigation.txt"))
    assert report.kind == "present"
    assert report.mitigation_duty is False
    assert [issue.kind for issue in report.issues] == ["no_mitigation"]


def test_silent_contract_reports_no_clause():
    report = check_force_majeure(_fixture("silent.txt"))
    assert report.kind == "silent"
    assert report.checked is False
    assert report.events == ()
    assert report.issues == ()


def test_body_topic_without_heading_counts():
    report = check_force_majeure(_fixture("body-topic.txt"))
    assert report.kind == "present"
    assert report.clause_indices == (3,)
    assert report.issues == ()


def test_passing_mention_does_not_count():
    report = check_force_majeure(_fixture("passing-mention.txt"))
    assert report.kind == "silent"
    assert report.issues == ()


def test_json_round_trip():
    report = check_force_majeure(_fixture("complete.txt"))
    data = json.loads(render_force_majeure_json(report))
    assert data == force_majeure_to_dict(report)
    assert data["kind"] == "present"
    assert data["notice_days"] == 10
    assert data["termination_threshold_days"] == 90
    assert data["issues"] == []


def test_markdown_renders_issues():
    report = check_force_majeure(_fixture("narrow.txt"))
    text = render_force_majeure_markdown(report, "narrow.txt")
    assert "Force majeure: **Force majeure clause present**" in text
    assert "- **Events covered:** natural_disaster" in text
    assert "[narrow_definition]" in text
    assert "[no_notice]" in text


def test_markdown_silent_contract():
    report = check_force_majeure(_fixture("silent.txt"))
    text = render_force_majeure_markdown(report, "silent.txt")
    assert "Force majeure: **No force majeure clause**" in text
    assert "No force majeure clause found" in text
