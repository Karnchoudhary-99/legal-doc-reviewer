"""Tests for the warranty check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.warranty import (
    check_warranty,
    render_warranty_json,
    render_warranty_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "warranty"


def _check(name: str):
    return check_warranty((FIXTURES / name).read_text(encoding="utf-8"))


def _kinds(report) -> list[str]:
    return [issue.kind for issue in report.issues]


def test_complete_warranty_has_no_issues():
    report = _check("complete.txt")
    assert report.kind == "present"
    assert report.checked
    assert report.warrantor == "mutual"
    assert report.scope == (
        "professional_services",
        "conformance",
        "non_infringement",
        "compliance_with_law",
        "no_malware",
        "authority",
    )
    assert report.period_days == 360
    assert report.period_as_written == "twelve (12) months"
    assert report.disclaimer == "implied"
    assert report.remedy == "repair_replace_refund"
    assert not report.exclusive_remedy
    assert report.claim_notice_days == 30
    assert report.issues == ()


def test_implied_disclaimer_with_express_warranties_not_flagged():
    # Disclaiming the implied warranties beside express ones is
    # normal drafting, not a trap.
    report = _check("complete.txt")
    assert report.disclaimer == "implied"
    assert "all_warranties_disclaimed" not in _kinds(report)


def test_as_is_disclaims_everything():
    report = _check("as-is.txt")
    assert report.kind == "present"
    assert report.warrantor == "none"
    assert report.scope == ()
    assert report.disclaimer == "all"
    assert _kinds(report) == ["all_warranties_disclaimed"]


def test_implied_only_promises_nothing():
    report = _check("implied-only.txt")
    assert report.disclaimer == "implied"
    assert report.scope == ()
    assert _kinds(report) == ["no_express_warranty"]


def test_short_warranty_period_flagged():
    report = _check("short-period.txt")
    assert report.period_days == 30
    assert report.period_as_written == "thirty (30) days"
    assert _kinds(report) == ["short_warranty_period"]
    assert "thirty (30) days" in report.issues[0].message


def test_no_remedy_flagged():
    report = _check("no-remedy.txt")
    assert report.remedy == "unstated"
    assert _kinds(report) == ["no_warranty_remedy"]


def test_exclusive_remedy_without_refund_flagged():
    report = _check("exclusive-no-refund.txt")
    assert report.remedy == "repair_replace"
    assert report.exclusive_remedy
    assert _kinds(report) == ["exclusive_remedy_no_refund"]


def test_short_claim_notice_flagged():
    report = _check("short-claim-notice.txt")
    assert report.claim_notice_days == 7
    assert _kinds(report) == ["short_claim_notice"]


def test_passing_mention_is_not_a_warranty_clause():
    report = _check("passing-mention.txt")
    assert report.kind == "silent"
    assert not report.checked
    assert report.issues == ()


def test_no_warranty_clause_is_silent_not_flagged():
    report = check_warranty(
        "SERVICES AGREEMENT\n\n1. Services\nBeta shall provide services.\n"
    )
    assert report.kind == "silent"
    assert report.issues == ()


def test_provider_only_warrantor():
    report = check_warranty(
        "SERVICES AGREEMENT\n\n1. Warranties\n"
        "The provider warrants that the services will be performed "
        "in a professional manner. The provider shall re-perform "
        "any non-conforming services.\n"
    )
    assert report.warrantor == "provider"
    assert report.scope == ("professional_services",)
    assert report.remedy == "repair_replace"
    assert report.issues == ()


def test_period_in_days_without_number_word():
    report = check_warranty(
        "SERVICES AGREEMENT\n\n1. Warranties\n"
        "The provider warrants that the deliverables will conform "
        "to the specifications for a period of 90 days from "
        "delivery. The provider shall repair or replace them.\n"
    )
    assert report.period_days == 90
    assert report.period_as_written == "90 days"
    # 90 days is the floor, not under it.
    assert report.issues == ()


def test_unstated_period_reported_not_flagged():
    report = check_warranty(
        "SERVICES AGREEMENT\n\n1. Warranties\n"
        "The provider warrants that the services will be performed "
        "in a professional manner and shall re-perform them if "
        "they are not.\n"
    )
    assert report.period_days is None
    assert report.period_as_written is None
    assert report.issues == ()


def test_markdown_report():
    md = render_warranty_markdown(_check("complete.txt"), "complete.txt")
    assert "# Warranty" in md
    assert "Warranty: **Warranty clause present**" in md
    assert "- **Warrantor:** Mutual (each party warrants)" in md
    assert "- **Warranty period:** twelve (12) months (360 days)" in md
    assert "- **Disclaimer:** Implied warranties disclaimed" in md
    assert "No warranty issues" in md


def test_markdown_silent_report():
    md = render_warranty_markdown(_check("passing-mention.txt"))
    assert "Warranty: **No warranty clause**" in md
    assert "leaves warranties to the background law" in md


def test_json_report():
    data = json.loads(render_warranty_json(_check("as-is.txt")))
    assert data["kind"] == "present"
    assert data["disclaimer"] == "all"
    assert data["period_days"] is None
    assert [issue["kind"] for issue in data["issues"]] == ["all_warranties_disclaimed"]
