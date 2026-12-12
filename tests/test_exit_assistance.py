"""Tests for the exit assistance check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.exit_assistance import (
    check_exit_assistance,
    render_exit_assistance_json,
    render_exit_assistance_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "exit_assistance"


def _report(name: str):
    return check_exit_assistance((FIXTURES / name).read_text(encoding="utf-8"))


def _kinds(name: str) -> list[str]:
    return [issue.kind for issue in _report(name).issues]


def test_complete_terms_have_no_issues():
    report = _report("complete.txt")
    assert report.kind == "present"
    assert report.checked
    assert report.issues == ()


def test_complete_terms_extracted_as_written():
    report = _report("complete.txt")
    assert report.assistance_offered
    assert report.period_days == 90
    assert report.period_as_written == "ninety (90) days"
    assert report.fees == "included"
    assert report.data_return_usable
    assert report.deletion_certified
    assert report.successor_cooperation
    assert not report.withholding_allowed
    assert not report.discretionary_termination
    assert report.knowledge_transfer


def test_no_exit_assistance_flagged():
    report = _report("no-assistance.txt")
    assert [issue.kind for issue in report.issues] == ["no_exit_assistance"]
    assert not report.assistance_offered


def test_short_assistance_period_flagged():
    assert _kinds("short-period.txt") == ["short_assistance_period"]
    assert _report("short-period.txt").period_days == 30


def test_premium_exit_fees_flagged():
    report = _report("premium-fees.txt")
    assert [issue.kind for issue in report.issues] == ["premium_exit_fees"]
    assert report.fees == "premium"


def test_exit_fees_unstated_flagged():
    report = _report("fees-unstated.txt")
    assert [issue.kind for issue in report.issues] == ["exit_fees_unstated"]
    assert report.fees == "unstated"


def test_no_data_return_flagged():
    assert _kinds("no-data-return.txt") == ["no_data_return"]
    assert not _report("no-data-return.txt").data_return_usable


def test_deletion_not_certified_flagged():
    assert _kinds("deletion-not-certified.txt") == ["deletion_not_certified"]
    assert not _report("deletion-not-certified.txt").deletion_certified


def test_no_successor_cooperation_flagged():
    assert _kinds("no-successor-cooperation.txt") == ["no_successor_cooperation"]


def test_data_withheld_pending_payment_flagged():
    report = _report("withholding-pending-payment.txt")
    assert [issue.kind for issue in report.issues] == [
        "data_withheld_pending_payment"
    ]
    assert report.withholding_allowed


def test_assistance_terminable_at_discretion_flagged():
    report = _report("discretionary-termination.txt")
    assert [issue.kind for issue in report.issues] == [
        "assistance_terminable_at_discretion"
    ]
    assert report.discretionary_termination


def test_no_knowledge_transfer_flagged():
    assert _kinds("no-knowledge-transfer.txt") == ["no_knowledge_transfer"]


def test_silent_contract_reported_not_flagged():
    report = _report("silent.txt")
    assert report.kind == "silent"
    assert not report.checked
    assert report.issues == ()


def test_passing_mention_is_not_an_exit_clause():
    report = _report("passing-mention.txt")
    assert report.kind == "silent"
    assert report.issues == ()


def test_three_month_period_is_not_short():
    text = (
        "1. Transition Services\n"
        "On termination, the provider shall provide transition "
        "services for three (3) months after termination. "
        "Transition services are included in the fees. The "
        "provider shall export all customer data in a "
        "machine-readable format and certify deletion of "
        "remaining copies. The provider shall cooperate with "
        "any successor provider and provide knowledge "
        "transfer to the customer.\n"
    )
    report = check_exit_assistance(text)
    assert report.period_days == 90
    assert report.period_as_written == "three (3) months"
    assert report.issues == ()


def test_data_return_without_usable_format_flagged():
    text = (
        "1. Exit Assistance\n"
        "On termination, the provider shall provide exit "
        "assistance for ninety (90) days after termination "
        "at no additional charge. The provider shall return "
        "customer data in whatever format it chooses and "
        "certify deletion of remaining copies. The provider "
        "shall cooperate with any successor provider and "
        "provide knowledge transfer.\n"
    )
    report = check_exit_assistance(text)
    assert [issue.kind for issue in report.issues] == ["no_data_return"]


def test_assistance_only_while_fees_paid_flagged():
    text = (
        "1. Exit Assistance\n"
        "On termination, the provider shall provide exit "
        "assistance for ninety (90) days after termination "
        "at no additional charge. Exit assistance is "
        "provided only while fees are paid in full. The "
        "provider shall export all customer data in a "
        "machine-readable format and certify deletion of "
        "remaining copies. The provider shall cooperate "
        "with any successor provider and provide knowledge "
        "transfer.\n"
    )
    report = check_exit_assistance(text)
    assert [issue.kind for issue in report.issues] == [
        "assistance_terminable_at_discretion"
    ]


def test_json_rendering():
    data = json.loads(render_exit_assistance_json(_report("complete.txt")))
    assert data["kind"] == "present"
    assert data["assistance_offered"] is True
    assert data["period_days"] == 90
    assert data["fees"] == "included"
    assert data["issues"] == []


def test_markdown_rendering_complete():
    out = render_exit_assistance_markdown(_report("complete.txt"), "complete.txt")
    assert "Exit assistance: **Exit assistance clause present**" in out
    assert "- **Assistance period:** ninety (90) days" in out
    assert "No exit assistance issues" in out


def test_markdown_rendering_silent():
    out = render_exit_assistance_markdown(_report("silent.txt"))
    assert "Exit assistance: **No exit assistance clause**" in out
    assert "never says what help the customer gets leaving" in out
