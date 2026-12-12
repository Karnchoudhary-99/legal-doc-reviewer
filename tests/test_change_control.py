"""Tests for the change control check."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from legal_doc_reviewer.change_control import (
    change_control_to_dict,
    check_change_control,
    render_change_control_json,
    render_change_control_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "change_control"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _check(name: str):
    return check_change_control(
        (FIXTURES / name).read_text(encoding="utf-8")
    )


def _kinds(name: str) -> list[str]:
    return [issue.kind for issue in _check(name).issues]


def test_complete_clause_has_no_issues():
    report = _check("complete.txt")
    assert report.kind == "present"
    assert report.checked is True
    assert report.written_request_required is True
    assert report.impact_assessment is True
    assert report.fees_impact_stated is True
    assert report.timetable_impact_stated is True
    assert report.approval_required is True
    assert report.rejection_right is True
    assert report.emergency_route is True
    assert report.deemed_approval is False
    assert report.oral_changes_allowed is False
    assert report.proceed_without_approval is False
    assert report.unilateral_scope_change is False
    assert report.assessment_fee is False
    assert report.response_days == 10
    assert report.response_as_written == "ten (10) days"
    assert report.issues == ()


@pytest.mark.parametrize(
    ("fixture", "kind"),
    [
        ("no-written-request.txt", "no_written_request"),
        ("no-impact-assessment.txt", "no_impact_assessment"),
        (
            "no-fee-or-timetable-impact.txt",
            "no_fee_or_timetable_impact",
        ),
        ("no-approval-required.txt", "no_approval_required"),
        (
            "proceed-without-approval.txt",
            "proceed_without_approval",
        ),
        ("deemed-approval.txt", "deemed_approval"),
        ("oral-changes.txt", "oral_changes_allowed"),
        (
            "unilateral-scope-change.txt",
            "unilateral_scope_change",
        ),
        ("no-rejection-right.txt", "no_rejection_right"),
        ("assessment-fee.txt", "assessment_fee"),
        ("no-response-period.txt", "no_response_period"),
        ("slow-response.txt", "slow_response"),
        ("no-emergency-route.txt", "no_emergency_route"),
    ],
)
def test_each_trap_is_the_only_issue(fixture, kind):
    assert _kinds(fixture) == [kind]


def test_deemed_approval_period_as_written():
    report = _check("deemed-approval.txt")
    assert report.deemed_approval is True
    assert report.deemed_approval_days == 5
    assert report.deemed_approval_as_written == "five days"


def test_slow_response_period_as_written():
    report = _check("slow-response.txt")
    assert report.response_days == 30
    assert report.response_as_written == "thirty (30) days"
    assert "thirty (30) days" in report.issues[0].message


def test_silent_contract_is_reported_not_flagged():
    report = _check("silent.txt")
    assert report.kind == "silent"
    assert report.checked is False
    assert report.issues == ()


def test_passing_mentions_do_not_count():
    # Change of control, change in law and a written
    # amendment requirement belong to other checks.
    report = _check("passing-mention.txt")
    assert report.kind == "silent"
    assert report.issues == ()


def test_negations_read_as_negations():
    report = _check("negations.txt")
    assert report.oral_changes_allowed is False
    assert report.assessment_fee is False
    assert report.issues == ()


def test_sample_contract_is_silent():
    report = check_change_control(
        SAMPLE.read_text(encoding="utf-8")
    )
    assert report.kind == "silent"
    assert report.issues == ()


def test_heading_alone_counts_as_present():
    report = check_change_control(
        "2. Change Control\nThe parties shall discuss changes.\n"
    )
    assert report.kind == "present"
    assert report.issues


def test_to_dict_shape():
    data = change_control_to_dict(_check("deemed-approval.txt"))
    assert data["kind"] == "present"
    assert data["deemed_approval"] is True
    assert data["deemed_approval_days"] == 5
    assert data["response_days"] == 10
    assert [issue["kind"] for issue in data["issues"]] == [
        "deemed_approval"
    ]


def test_render_json_round_trips():
    data = json.loads(
        render_change_control_json(_check("complete.txt"))
    )
    assert data["kind"] == "present"
    assert data["issues"] == []


def test_render_markdown_complete():
    md = render_change_control_markdown(
        _check("complete.txt"), "complete.txt"
    )
    assert "Change control: **Change control present**" in md
    assert "- **Written change request required:** Yes" in md
    assert "- **Response period:** ten (10) days" in md
    assert "No change-control issues" in md


def test_render_markdown_silent():
    md = render_change_control_markdown(_check("silent.txt"))
    assert "Change control: **No change control**" in md
    assert "No change control clause found" in md


def test_render_markdown_trap():
    md = render_change_control_markdown(
        _check("oral-changes.txt")
    )
    assert "[oral_changes_allowed]" in md
