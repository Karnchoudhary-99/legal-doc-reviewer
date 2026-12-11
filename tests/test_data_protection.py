"""Tests for the data protection check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.data_protection import (
    check_data_protection,
    render_data_protection_json,
    render_data_protection_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "data_protection"


def _check(name: str):
    return check_data_protection((FIXTURES / name).read_text(encoding="utf-8"))


def _kinds(report) -> list[str]:
    return [issue.kind for issue in report.issues]


def test_complete_terms_have_no_issues():
    report = _check("complete.txt")
    assert report.kind == "present"
    assert report.checked
    assert report.roles == "controller_processor"
    assert report.instructions_only
    assert report.security_measures == (
        "encryption",
        "access_controls",
        "pseudonymisation",
    )
    assert report.subprocessors == "consent_required"
    assert report.breach_notice
    assert report.breach_notice_hours == 48
    assert report.data_subject_assistance
    assert report.return_or_delete
    assert report.transfers_mentioned
    assert report.transfer_safeguards
    assert report.audit_right
    assert report.issues == ()


def test_no_instructions_limit_flagged():
    assert _kinds(_check("no-instructions.txt")) == ["no_instructions_limit"]


def test_no_security_measures_flagged():
    report = _check("no-security.txt")
    assert report.security_measures == ()
    assert _kinds(report) == ["no_security_measures"]


def test_unrestricted_subprocessors_flagged():
    report = _check("unrestricted-subprocessors.txt")
    assert report.subprocessors == "unrestricted"
    assert _kinds(report) == ["unrestricted_subprocessors"]


def test_consent_required_is_not_unrestricted():
    # "shall not engage ... without the prior written consent"
    # contains "engage ... without consent" but means the
    # opposite of unrestricted.
    report = _check("complete.txt")
    assert report.subprocessors == "consent_required"
    assert "unrestricted_subprocessors" not in _kinds(report)


def test_no_breach_notice_flagged():
    report = _check("no-breach-notice.txt")
    assert not report.breach_notice
    assert _kinds(report) == ["no_breach_notice"]


def test_slow_breach_notice_flagged():
    report = _check("slow-breach-notice.txt")
    assert report.breach_notice_hours == 168
    assert _kinds(report) == ["slow_breach_notice"]
    assert "168 hours" in report.issues[0].message


def test_no_return_or_delete_flagged():
    assert _kinds(_check("no-return-delete.txt")) == ["no_return_or_delete"]


def test_transfer_without_safeguards_flagged():
    report = _check("transfer-no-safeguards.txt")
    assert report.transfers_mentioned
    assert not report.transfer_safeguards
    assert _kinds(report) == ["transfer_without_safeguards"]


def test_no_data_subject_assistance_flagged():
    assert _kinds(_check("no-assistance.txt")) == ["no_data_subject_assistance"]


def test_passing_mention_is_not_a_data_protection_clause():
    report = _check("passing-mention.txt")
    assert report.kind == "silent"
    assert not report.checked
    assert report.issues == ()


def test_no_clause_is_silent_not_flagged():
    report = check_data_protection(
        "SERVICES AGREEMENT\n\n1. Services\nBeta shall provide services.\n"
    )
    assert report.kind == "silent"
    assert report.issues == ()


def test_joint_controllers_need_no_instructions_limit():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    text = text.replace(
        "The client is the controller and the provider is the "
        "processor of personal data. The provider shall process "
        "personal data only on the documented instructions of "
        "the client.",
        "The parties are joint controllers of the personal data.",
    )
    report = check_data_protection(text)
    assert report.roles == "joint_controllers"
    assert not report.instructions_only
    assert "no_instructions_limit" not in _kinds(report)


def test_breach_notice_without_window_not_flagged():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    text = text.replace(
        " without undue delay and in any event within 48 hours "
        "after becoming aware of it",
        " without undue delay",
    )
    report = check_data_protection(text)
    assert report.breach_notice
    assert report.breach_notice_hours is None
    assert report.issues == ()


def test_notice_and_objection_subprocessors():
    text = (FIXTURES / "complete.txt").read_text(encoding="utf-8")
    text = text.replace(
        "The provider shall not engage any sub-processor without "
        "the prior written consent of the client.",
        "The provider shall give notice of any new sub-processor "
        "and the client may object to the sub-processor.",
    )
    report = check_data_protection(text)
    assert report.subprocessors == "notice_objection"
    assert report.issues == ()


def test_markdown_report():
    md = render_data_protection_markdown(_check("complete.txt"), "complete.txt")
    assert "# Data Protection" in md
    assert "Data protection: **Data protection clause present**" in md
    assert "- **Roles:** Client is controller, provider is processor" in md
    assert "- **Breach notice:** Yes, within 48 hours" in md
    assert "No data protection issues" in md


def test_markdown_silent_report():
    md = render_data_protection_markdown(_check("passing-mention.txt"))
    assert "Data protection: **No data protection clause**" in md
    assert "does not deal with personal data" in md


def test_json_report():
    data = json.loads(render_data_protection_json(_check("slow-breach-notice.txt")))
    assert data["kind"] == "present"
    assert data["breach_notice_hours"] == 168
    assert [issue["kind"] for issue in data["issues"]] == ["slow_breach_notice"]
