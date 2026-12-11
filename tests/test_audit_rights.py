"""Tests for the audit rights check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.audit_rights import (
    check_audit_rights,
    render_audit_rights_json,
    render_audit_rights_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "audit_rights"


def _report(name: str):
    return check_audit_rights((FIXTURES / name).read_text(encoding="utf-8"))


def _kinds(name: str) -> list[str]:
    return [issue.kind for issue in _report(name).issues]


def test_complete_terms_have_no_issues():
    report = _report("complete.txt")
    assert report.kind == "present"
    assert report.checked
    assert report.issues == ()


def test_complete_terms_extracted_as_written():
    report = _report("complete.txt")
    assert report.scope == ("records", "premises")
    assert report.notice_days == 10
    assert report.notice_as_written == "ten (10) business days"
    assert report.frequency_per_year == 1
    assert report.business_hours
    assert report.confidentiality
    assert report.independent_auditor
    assert report.copies_allowed
    assert report.cost_bearer == "underpayment_shift"
    assert report.underpayment_threshold_percent == 5.0
    assert report.lookback_years == 2


def test_no_notice_period_flagged():
    assert _kinds("no-notice.txt") == ["no_notice_period"]
    assert not _report("no-notice.txt").notice_duty


def test_reasonable_notice_is_a_duty_without_a_period():
    report = _report("reasonable-notice.txt")
    assert [issue.kind for issue in report.issues] == ["no_notice_period"]
    assert report.notice_days is None
    assert report.notice_duty
    assert "reasonable notice" in report.issues[0].message


def test_short_notice_flagged():
    report = _report("short-notice.txt")
    assert [issue.kind for issue in report.issues] == ["short_notice"]
    assert report.notice_days == 2


def test_no_frequency_limit_flagged():
    assert _kinds("no-frequency.txt") == ["no_frequency_limit"]


def test_at_any_time_is_unlimited_frequency():
    report = _report("unlimited-frequency.txt")
    assert [issue.kind for issue in report.issues] == ["unlimited_frequency"]
    assert report.unlimited_frequency


def test_no_confidentiality_flagged():
    assert _kinds("no-confidentiality.txt") == ["no_confidentiality"]


def test_audited_party_pays_flagged():
    report = _report("audited-pays.txt")
    assert [issue.kind for issue in report.issues] == ["audited_party_pays"]
    assert report.cost_bearer == "audited_party"


def test_high_underpayment_threshold_flagged():
    report = _report("high-threshold.txt")
    assert [issue.kind for issue in report.issues] == [
        "high_underpayment_threshold"
    ]
    assert report.underpayment_threshold_percent == 25.0


def test_no_lookback_limit_flagged():
    assert _kinds("no-lookback.txt") == ["no_lookback_limit"]


def test_long_lookback_flagged():
    report = _report("long-lookback.txt")
    assert [issue.kind for issue in report.issues] == ["long_lookback"]
    assert report.lookback_years == 7


def test_unbounded_access_flagged():
    assert _kinds("unbounded-access.txt") == ["unbounded_access"]


def test_passing_mention_is_silent():
    report = _report("passing-mention.txt")
    assert report.kind == "silent"
    assert report.issues == ()


def test_audited_financial_statements_are_silent():
    assert _report("financial-statements.txt").kind == "silent"


def test_data_protection_audit_is_silent():
    # Auditing the processing of personal data belongs to
    # the data protection check, not this one.
    assert _report("data-protection-audit.txt").kind == "silent"


def test_sample_contract_is_silent():
    sample = Path(__file__).parent / "fixtures" / "sample_contract.txt"
    report = check_audit_rights(sample.read_text(encoding="utf-8"))
    assert report.kind == "silent"
    assert report.issues == ()


def test_body_only_clause_counts_without_audit_heading():
    text = (
        "SERVICES AGREEMENT\n\n"
        "1. Records\n"
        "The client may inspect the provider's books and records "
        "relating to the charges on thirty days' notice, once per "
        "year, during business hours. The auditor shall keep all "
        "information confidential. Records for the preceding "
        "three years may be inspected. The client shall bear the "
        "cost of the inspection.\n"
    )
    report = check_audit_rights(text)
    assert report.kind == "present"
    assert report.notice_days == 30
    assert report.frequency_per_year == 1
    assert report.cost_bearer == "auditing_party"
    assert report.issues == ()


def test_systems_and_personnel_scope():
    text = (
        "SERVICES AGREEMENT\n\n"
        "1. Audit\n"
        "The client may audit the provider's systems and "
        "interview its personnel on ten days' notice, once per "
        "year, during business hours, under confidentiality, "
        "for the preceding two years.\n"
    )
    report = check_audit_rights(text)
    assert "systems" in report.scope
    assert "personnel" in report.scope


def test_markdown_report():
    md = render_audit_rights_markdown(_report("complete.txt"), "complete.txt")
    assert "Audit rights: **Audit clause present**" in md
    assert "- **Notice:** ten (10) business days" in md
    assert "- **Frequency:** once per year" in md
    assert "No audit rights issues" in md


def test_markdown_silent_report():
    md = render_audit_rights_markdown(_report("passing-mention.txt"))
    assert "Audit rights: **No audit clause**" in md


def test_json_report():
    data = json.loads(render_audit_rights_json(_report("audited-pays.txt")))
    assert data["kind"] == "present"
    assert data["cost_bearer"] == "audited_party"
    assert [issue["kind"] for issue in data["issues"]] == ["audited_party_pays"]
