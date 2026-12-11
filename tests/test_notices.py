"""Tests for the notices check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.notices import (
    check_notices,
    render_notices_json,
    render_notices_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "notices"


def _check(name: str):
    return check_notices((FIXTURES / name).read_text(encoding="utf-8"))


def _kinds(report) -> list[str]:
    return [issue.kind for issue in report.issues]


def test_complete_terms_have_no_issues():
    report = _check("complete.txt")
    assert report.kind == "present"
    assert report.checked
    assert report.writing_required
    assert not report.oral_allowed
    assert report.methods == (
        "personal_delivery",
        "courier",
        "registered_mail",
        "email",
    )
    assert report.addresses_stated
    assert report.deemed_receipt
    assert not report.deemed_on_sending
    assert report.email_confirmation
    assert not report.email_excluded
    assert report.address_change
    assert report.issues == ()


def test_oral_notices_flagged():
    report = _check("oral-notices.txt")
    assert report.oral_allowed
    assert _kinds(report) == ["oral_notices_allowed"]


def test_no_writing_requirement_flagged():
    report = _check("no-writing.txt")
    assert not report.writing_required
    assert _kinds(report) == ["no_writing_requirement"]


def test_no_delivery_methods_flagged():
    report = _check("no-methods.txt")
    assert report.methods == ()
    assert _kinds(report) == ["no_delivery_methods"]


def test_no_notice_addresses_flagged():
    report = _check("no-addresses.txt")
    assert not report.addresses_stated
    assert _kinds(report) == ["no_notice_addresses"]


def test_no_deemed_receipt_flagged():
    report = _check("no-deemed-receipt.txt")
    assert not report.deemed_receipt
    assert _kinds(report) == ["no_deemed_receipt"]


def test_deemed_on_sending_flagged():
    report = _check("deemed-on-sending.txt")
    assert report.deemed_on_sending
    assert _kinds(report) == ["deemed_on_sending"]


def test_email_without_confirmation_flagged():
    report = _check("email-no-confirmation.txt")
    assert "email" in report.methods
    assert not report.email_confirmation
    assert _kinds(report) == ["email_without_confirmation"]


def test_email_not_valid_flagged_and_not_a_method():
    # "Notice by email shall not be valid" is an exclusion,
    # not a permission — email must not appear as a method.
    report = _check("email-not-valid.txt")
    assert report.email_excluded
    assert "email" not in report.methods
    assert _kinds(report) == ["email_not_valid"]


def test_no_address_change_flagged():
    report = _check("no-address-change.txt")
    assert report.addresses_stated
    assert not report.address_change
    assert _kinds(report) == ["no_address_change"]


def test_fax_only_flagged():
    report = _check("fax-only.txt")
    assert report.methods == ("fax",)
    assert _kinds(report) == ["fax_only"]


def test_passing_mention_is_silent():
    # A termination clause setting a notice period is not a
    # notices clause.
    report = _check("passing-mention.txt")
    assert report.kind == "silent"
    assert not report.checked
    assert report.issues == ()


def test_oral_negation_is_not_permission():
    text = (
        "1. Notices\n"
        "All notices under this agreement must be in writing "
        "and sent by email to the notice address set out below. "
        "Oral notices are not effective. A notice sent by email "
        "is deemed received on confirmation of receipt. Either "
        "party may change its notice address by notice.\n"
    )
    report = check_notices(text)
    assert not report.oral_allowed
    assert report.issues == ()


def test_json_rendering():
    data = json.loads(render_notices_json(_check("complete.txt")))
    assert data["kind"] == "present"
    assert data["methods"] == [
        "personal_delivery",
        "courier",
        "registered_mail",
        "email",
    ]
    assert data["issues"] == []


def test_markdown_rendering():
    md = render_notices_markdown(_check("fax-only.txt"), "fax-only.txt")
    assert "# Notices" in md
    assert "Notices: **Notices clause present**" in md
    assert "- **Delivery methods:** Fax" in md
    assert "[fax_only]" in md


def test_markdown_silent():
    md = render_notices_markdown(_check("passing-mention.txt"))
    assert "No notices clause found" in md


def test_lone_direction_in_other_clause_is_silent():
    # A destination stated inside a disputes clause is not a
    # notices clause — it states where, not the notices terms.
    text = (
        "1. Governing Law and Disputes\n"
        "Any dispute shall be resolved by binding arbitration. "
        "Notices under this agreement shall be sent to the "
        "London office.\n"
    )
    report = check_notices(text)
    assert report.kind == "silent"
    assert report.issues == ()
