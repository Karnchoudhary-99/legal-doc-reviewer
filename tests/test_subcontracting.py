"""Tests for the subcontracting check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.subcontracting import (
    check_subcontracting,
    render_subcontracting_json,
    render_subcontracting_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "subcontracting"


def _report(name: str):
    return check_subcontracting((FIXTURES / name).read_text(encoding="utf-8"))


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
    assert report.consent_required
    assert report.notice_days == 30
    assert report.notice_as_written == "thirty (30) days"
    assert report.approved_list
    assert report.objection_right
    assert report.flow_down
    assert report.liability_retained
    assert not report.liability_disclaimed
    assert not report.affiliate_carveout


def test_unrestricted_subcontracting_flagged():
    report = _report("unrestricted.txt")
    assert [issue.kind for issue in report.issues] == [
        "unrestricted_subcontracting"
    ]
    assert report.permission == "unrestricted"
    assert not report.consent_required


def test_permission_unstated_flagged():
    report = _report("permission-unstated.txt")
    assert [issue.kind for issue in report.issues] == ["permission_unstated"]
    assert report.permission == "unstated"
    assert report.notice_days is None


def test_short_notice_period_flagged():
    assert _kinds("short-notice.txt") == ["short_notice_period"]
    assert _report("short-notice.txt").notice_days == 7


def test_no_flow_down_flagged():
    assert _kinds("no-flow-down.txt") == ["no_flow_down"]
    assert not _report("no-flow-down.txt").flow_down


def test_no_liability_retained_flagged():
    assert _kinds("no-liability.txt") == ["no_liability_retained"]
    assert not _report("no-liability.txt").liability_retained


def test_liability_disclaimed_flagged():
    report = _report("liability-disclaimed.txt")
    assert [issue.kind for issue in report.issues] == ["liability_disclaimed"]
    assert report.liability_disclaimed
    assert not report.liability_retained


def test_no_objection_right_flagged():
    assert _kinds("no-objection.txt") == ["no_objection_right"]


def test_no_approved_list_flagged():
    assert _kinds("no-approved-list.txt") == ["no_approved_list"]


def test_affiliate_blanket_carveout_flagged():
    report = _report("affiliate-carveout.txt")
    assert [issue.kind for issue in report.issues] == [
        "affiliate_blanket_carveout"
    ]
    assert report.affiliate_carveout
    assert report.permission == "consent_required"


def test_silent_contract_reported_not_flagged():
    report = _report("silent.txt")
    assert report.kind == "silent"
    assert not report.checked
    assert report.issues == ()


def test_passing_mention_is_not_a_subcontracting_clause():
    report = _report("passing-mention.txt")
    assert report.kind == "silent"
    assert report.issues == ()


def test_outright_prohibition_has_no_safeguard_issues():
    text = (
        "1. Subcontracting\n"
        "The provider shall not subcontract any of its "
        "obligations under this agreement.\n"
    )
    report = check_subcontracting(text)
    assert report.permission == "prohibited"
    assert report.issues == ()


def test_notice_only_permission():
    text = (
        "1. Subcontracting\n"
        "The provider shall give at least sixty (60) days' "
        "written notice before appointing any subcontractor. "
        "Only subcontractors listed in the approved "
        "subcontractor schedule may be used. The customer "
        "may object to any proposed subcontractor. Each "
        "subcontractor shall be bound by obligations no less "
        "protective than those in this agreement. The "
        "provider remains fully liable for the acts of its "
        "subcontractors.\n"
    )
    report = check_subcontracting(text)
    assert report.permission == "notice_only"
    assert report.notice_days == 60
    assert report.issues == ()


def test_json_rendering():
    data = json.loads(render_subcontracting_json(_report("complete.txt")))
    assert data["kind"] == "present"
    assert data["permission"] == "consent_required"
    assert data["notice_days"] == 30
    assert data["issues"] == []


def test_markdown_rendering_complete():
    out = render_subcontracting_markdown(_report("complete.txt"), "complete.txt")
    assert "Subcontracting: **Subcontracting clause present**" in out
    assert "- **Permission:** Prior consent required" in out
    assert "No subcontracting issues" in out


def test_markdown_rendering_silent():
    out = render_subcontracting_markdown(_report("silent.txt"))
    assert "Subcontracting: **No subcontracting clause**" in out
    assert "never says who else may do the work" in out
