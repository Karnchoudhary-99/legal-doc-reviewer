"""Tests for the publicity check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.publicity import (
    check_publicity,
    render_publicity_json,
    render_publicity_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "publicity"


def _report(name: str):
    return check_publicity((FIXTURES / name).read_text(encoding="utf-8"))


def _kinds(name: str) -> list[str]:
    return [issue.kind for issue in _report(name).issues]


def test_complete_terms_have_no_issues():
    report = _report("complete.txt")
    assert report.kind == "present"
    assert report.checked
    assert report.issues == ()


def test_complete_terms_extracted_as_written():
    report = _report("complete.txt")
    assert report.permission == "consent_required"
    assert "marketing materials" in report.covered_uses
    assert "press releases" in report.covered_uses
    assert "customer lists" in report.covered_uses
    assert "case studies" in report.covered_uses
    assert "logo" in report.covered_uses
    assert report.approval_required
    assert report.revocation_right
    assert report.removal_duty
    assert report.removal_period_days == 30
    assert report.removal_period_as_written == "thirty (30) days"
    assert not report.deemed_consent
    assert not report.deemed_approval
    assert not report.survives_termination
    assert not report.endorsement_allowed
    assert not report.one_sided
    assert not report.disclosure_allowed


def test_use_without_consent_flagged():
    report = _report("use-without-consent.txt")
    assert [issue.kind for issue in report.issues] == ["use_without_consent"]
    assert report.permission == "without_consent"


def test_consent_requirement_unstated_flagged():
    assert _kinds("consent-unstated.txt") == ["consent_requirement_unstated"]
    assert _report("consent-unstated.txt").permission == "unstated"


def test_no_prior_approval_flagged():
    assert _kinds("no-prior-approval.txt") == ["no_prior_approval_of_materials"]


def test_deemed_consent_flagged():
    assert _kinds("deemed-consent.txt") == ["deemed_consent"]
    assert _report("deemed-consent.txt").deemed_consent


def test_deemed_approval_flagged():
    assert _kinds("deemed-approval.txt") == ["deemed_approval"]
    assert _report("deemed-approval.txt").deemed_approval


def test_no_revocation_right_flagged():
    assert _kinds("no-revocation.txt") == ["no_revocation_right"]


def test_no_removal_duty_flagged():
    assert _kinds("no-removal.txt") == ["no_removal_duty"]
    assert not _report("no-removal.txt").removal_duty


def test_slow_removal_flagged():
    assert _kinds("slow-removal.txt") == ["slow_removal"]
    assert _report("slow-removal.txt").removal_period_days == 90


def test_use_survives_termination_flagged():
    assert _kinds("survives-termination.txt") == ["use_survives_termination"]


def test_endorsement_implied_flagged():
    assert _kinds("endorsement.txt") == ["endorsement_implied"]


def test_one_sided_publicity_flagged():
    assert _kinds("one-sided.txt") == ["one_sided_publicity"]


def test_disclosure_of_terms_flagged():
    assert _kinds("disclosure-of-terms.txt") == ["disclosure_of_terms"]


def test_silent_contract_reported_not_flagged():
    report = _report("silent.txt")
    assert report.kind == "silent"
    assert not report.checked
    assert report.issues == ()


def test_passing_mention_is_not_a_publicity_clause():
    report = _report("passing-mention.txt")
    assert report.kind == "silent"
    assert report.issues == ()


def test_outright_prohibition_carries_no_safeguard_issues():
    text = (
        "1. Publicity\n"
        "Neither party shall issue any press release about "
        "this agreement.\n"
    )
    report = check_publicity(text)
    assert report.permission == "prohibited"
    assert report.issues == ()


def test_only_with_consent_is_a_consent_requirement():
    text = (
        "1. Publicity\n"
        "The provider may use the customer's name in "
        "marketing materials only with the customer's prior "
        "written consent. Each use requires prior written "
        "approval of the materials. Consent may be withdrawn "
        "at any time. On withdrawal the provider shall remove "
        "the customer's name from its website within ten (10) "
        "days. The provider may publish a testimonial from "
        "the customer.\n"
    )
    report = check_publicity(text)
    assert report.permission == "consent_required"
    assert [issue.kind for issue in report.issues] == ["endorsement_implied"]


def test_removal_on_withdrawal_is_not_a_revocation_right():
    # "On withdrawal of consent, ... remove ..." states what
    # happens after a withdrawal; it never grants the right
    # to withdraw in the first place.
    assert not _report("no-revocation.txt").revocation_right
    assert _report("no-revocation.txt").removal_duty


def test_json_rendering():
    data = json.loads(render_publicity_json(_report("complete.txt")))
    assert data["kind"] == "present"
    assert data["permission"] == "consent_required"
    assert data["removal_period_days"] == 30
    assert data["issues"] == []


def test_markdown_rendering_complete():
    out = render_publicity_markdown(_report("complete.txt"), "complete.txt")
    assert "Publicity: **Publicity clause present**" in out
    assert "- **Removal period:** thirty (30) days" in out
    assert "No publicity issues" in out


def test_markdown_rendering_silent():
    out = render_publicity_markdown(_report("silent.txt"))
    assert "Publicity: **No publicity clause**" in out
    assert "never says whether either party may use" in out
