"""Tests for the insurance check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.insurance import (
    check_insurance,
    render_insurance_json,
    render_insurance_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "insurance"


def _check(name: str):
    return check_insurance((FIXTURES / name).read_text(encoding="utf-8"))


def _kinds(report) -> list[str]:
    return [issue.kind for issue in report.issues]


def test_complete_terms_have_no_issues():
    report = _check("complete.txt")
    assert report.kind == "present"
    assert report.checked
    assert report.coverage_types == (
        "general_liability",
        "professional_liability",
        "cyber",
    )
    assert report.minimum_limit == 1_000_000
    assert report.certificate
    assert report.additional_insured
    assert report.waiver_of_subrogation
    assert report.cancellation_notice_days == 30
    assert report.tail_months == 24
    assert not report.self_insurance_allowed
    assert report.issues == ()


def test_no_coverage_types_flagged():
    report = _check("no-coverage-types.txt")
    assert report.coverage_types == ()
    assert _kinds(report) == ["no_coverage_types"]


def test_no_minimum_limit_flagged():
    report = _check("no-minimum-limit.txt")
    assert report.minimum_limit is None
    assert _kinds(report) == ["no_minimum_limit"]


def test_low_minimum_limit_flagged():
    report = _check("low-minimum-limit.txt")
    assert report.minimum_limit == 500_000
    assert _kinds(report) == ["low_minimum_limit"]
    assert "500,000" in report.issues[0].message


def test_no_certificate_flagged():
    assert _kinds(_check("no-certificate.txt")) == ["no_certificate"]


def test_no_additional_insured_flagged():
    assert _kinds(_check("no-additional-insured.txt")) == [
        "no_additional_insured"
    ]


def test_no_cancellation_notice_flagged():
    report = _check("no-cancellation-notice.txt")
    assert report.cancellation_notice_days is None
    assert _kinds(report) == ["no_cancellation_notice"]


def test_short_cancellation_notice_flagged():
    report = _check("short-cancellation-notice.txt")
    assert report.cancellation_notice_days == 10
    assert _kinds(report) == ["short_cancellation_notice"]
    assert "10 days" in report.issues[0].message


def test_self_insurance_flagged():
    report = _check("self-insurance.txt")
    assert report.self_insurance_allowed
    assert _kinds(report) == ["self_insurance_allowed"]


def test_no_tail_coverage_flagged():
    report = _check("no-tail-coverage.txt")
    assert report.tail_months is None
    assert _kinds(report) == ["no_tail_coverage"]


def test_passing_mention_is_silent():
    report = _check("passing-mention.txt")
    assert report.kind == "silent"
    assert not report.checked
    assert report.issues == ()


def test_additional_insured_only_for_liability_lines():
    # Professional-only cover has no additional-insured
    # endorsement to attach to, so its absence is not flagged.
    text = (
        "1. Insurance\n"
        "The provider shall maintain professional liability "
        "insurance with limits of not less than $2,000,000 per "
        "claim, furnish a certificate of insurance on request, "
        "give at least 30 days' notice of cancellation, and "
        "maintain the coverage for two years after termination."
    )
    report = check_insurance(text)
    assert report.tail_months == 24
    assert report.issues == ()


def test_tail_only_for_claims_made_lines():
    # Occurrence-based general liability needs no tail.
    text = (
        "1. Insurance\n"
        "The provider shall maintain commercial general "
        "liability insurance with limits of not less than "
        "$2 million per occurrence, furnish a certificate of "
        "insurance on request, name the client as an "
        "additional insured, and give at least thirty days' "
        "notice of cancellation."
    )
    report = check_insurance(text)
    assert report.minimum_limit == 2_000_000
    assert report.cancellation_notice_days == 30
    assert report.issues == ()


def test_deductible_is_not_a_limit():
    # An amount that is not stated as a limit must not be
    # read as the minimum limit.
    text = (
        "1. Insurance\n"
        "The provider shall maintain commercial general "
        "liability insurance. The provider shall bear any "
        "deductible of $5,000 under the policy. The provider "
        "shall furnish a certificate of insurance on request, "
        "name the client as an additional insured, and give "
        "at least 30 days' notice of cancellation."
    )
    report = check_insurance(text)
    assert report.minimum_limit is None
    assert _kinds(report) == ["no_minimum_limit"]


def test_markdown_report():
    md = render_insurance_markdown(
        _check("short-cancellation-notice.txt"), "contract.txt"
    )
    assert "# Insurance" in md
    assert "Insurance: **Insurance clause present**" in md
    assert "- **Minimum limit:** 1,000,000" in md
    assert "- **Cancellation notice:** 10 days" in md
    assert "[short_cancellation_notice]" in md


def test_markdown_silent_report():
    md = render_insurance_markdown(_check("passing-mention.txt"))
    assert "Insurance: **No insurance clause**" in md


def test_json_report():
    data = json.loads(render_insurance_json(_check("complete.txt")))
    assert data["kind"] == "present"
    assert data["coverage_types"] == [
        "general_liability",
        "professional_liability",
        "cyber",
    ]
    assert data["minimum_limit"] == 1_000_000
    assert data["tail_months"] == 24
    assert data["issues"] == []
