"""Tests for the compliance check."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from legal_doc_reviewer.compliance import (
    check_compliance,
    compliance_to_dict,
    render_compliance_json,
    render_compliance_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "compliance"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _check(name: str):
    return check_compliance((FIXTURES / name).read_text(encoding="utf-8"))


def _kinds(name: str) -> list[str]:
    return [issue.kind for issue in _check(name).issues]


def test_complete_clause_has_no_issues():
    report = _check("complete.txt")
    assert report.kind == "present"
    assert report.checked is True
    assert report.compliance_with_laws is True
    assert report.anti_bribery is True
    assert report.sanctions is True
    assert report.modern_slavery is True
    assert report.environmental is True
    assert report.flow_down is True
    assert report.duty_to_report_breaches is True
    assert report.termination_or_suspension_right is True
    assert report.training_records_or_audit is True
    assert report.one_sided_duty is False
    assert report.disclaims_responsibility is False
    assert report.limited_to_signing_laws is False
    assert report.reporting_days == 5
    assert report.reporting_as_written == "five days"
    assert report.issues == ()


@pytest.mark.parametrize(
    ("fixture", "kind"),
    [
        ("no-compliance-with-laws.txt", "no_compliance_with_laws"),
        ("no-anti-bribery.txt", "no_anti_bribery_undertaking"),
        ("no-sanctions.txt", "no_sanctions_undertaking"),
        (
            "no-modern-slavery.txt",
            "no_modern_slavery_undertaking",
        ),
        ("no-flow-down.txt", "no_flow_down"),
        ("no-duty-to-report.txt", "no_duty_to_report_breaches"),
        (
            "no-termination-right.txt",
            "no_termination_right_for_breach",
        ),
        ("one-sided.txt", "one_sided_duty"),
        (
            "disclaims-responsibility.txt",
            "disclaims_compliance_responsibility",
        ),
        ("limited-to-signing-laws.txt", "limited_to_signing_laws"),
    ],
)
def test_each_trap_is_the_only_issue(fixture, kind):
    assert _kinds(fixture) == [kind]


def test_environmental_and_training_are_reported_not_flagged():
    report = _check("no-environmental-or-training.txt")
    assert report.environmental is False
    assert report.training_records_or_audit is False
    assert report.issues == ()


def test_silent_contract_is_reported_not_flagged():
    report = _check("silent.txt")
    assert report.kind == "silent"
    assert report.checked is False
    assert report.issues == ()


def test_governing_law_alone_is_not_compliance():
    report = _check("governing-law-only.txt")
    assert report.kind == "silent"
    assert report.issues == ()


def test_gdpr_compliance_alone_is_not_this_check():
    report = _check("gdpr-only.txt")
    assert report.kind == "silent"
    assert report.issues == ()


def test_comply_with_instructions_is_not_compliance():
    report = _check("instructions-only.txt")
    assert report.kind == "silent"
    assert report.issues == ()


def test_negations_read_as_negations():
    # "Shall not offer bribes" is a safeguard.
    report = _check("negations.txt")
    assert report.anti_bribery is True
    assert report.issues == ()


def test_sample_contract_is_silent():
    report = check_compliance(SAMPLE.read_text(encoding="utf-8"))
    assert report.kind == "silent"
    assert report.issues == ()


def test_heading_alone_counts_as_present():
    report = check_compliance(
        "2. Compliance\nThe parties shall act ethically.\n"
    )
    assert report.kind == "present"
    assert report.issues


def test_to_dict_shape():
    data = compliance_to_dict(_check("one-sided.txt"))
    assert data["kind"] == "present"
    assert data["one_sided_duty"] is True
    assert data["reporting_days"] == 5
    assert [issue["kind"] for issue in data["issues"]] == ["one_sided_duty"]


def test_render_json_round_trips():
    data = json.loads(render_compliance_json(_check("complete.txt")))
    assert data["kind"] == "present"
    assert data["issues"] == []


def test_render_markdown_complete():
    md = render_compliance_markdown(_check("complete.txt"), "complete.txt")
    assert "Compliance: **Compliance present**" in md
    assert "- **Compliance with applicable laws:** Yes" in md
    assert "- **Reporting period:** five days" in md
    assert "No compliance issues" in md


def test_render_markdown_silent():
    md = render_compliance_markdown(_check("silent.txt"))
    assert "Compliance: **No compliance**" in md
    assert "No compliance clause found" in md


def test_render_markdown_trap():
    md = render_compliance_markdown(_check("one-sided.txt"))
    assert "[one_sided_duty]" in md
