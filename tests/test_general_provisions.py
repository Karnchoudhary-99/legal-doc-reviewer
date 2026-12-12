"""Tests for the general provisions check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.general_provisions import (
    check_general_provisions,
    render_general_provisions_json,
    render_general_provisions_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "general_provisions"


def _report(name: str):
    return check_general_provisions(
        (FIXTURES / name).read_text(encoding="utf-8")
    )


def _kinds(name: str) -> list[str]:
    return [issue.kind for issue in _report(name).issues]


def test_complete_terms_have_no_issues():
    report = _report("complete.txt")
    assert report.kind == "present"
    assert report.checked
    assert report.issues == ()


def test_complete_terms_extracted_as_written():
    report = _report("complete.txt")
    assert report.entire_agreement
    assert report.severability
    assert not report.severability_reformation
    assert report.no_waiver
    assert report.written_amendment_required
    assert not report.oral_amendment_allowed
    assert not report.unilateral_amendment
    assert report.counterparts
    assert report.electronic_signatures
    assert not report.electronic_signatures_rejected
    assert report.third_party_beneficiaries == "none"
    assert report.headings_for_convenience
    assert not report.headings_part_of_agreement
    assert report.construction == "neutral"
    assert report.cumulative_remedies
    assert not report.exclusive_remedies
    assert report.order_of_precedence
    assert not report.provider_terms_prevail
    assert "entire agreement" in report.provisions
    assert "severability" in report.provisions
    assert "order of precedence" in report.provisions


def test_no_entire_agreement_flagged():
    assert _kinds("no-entire-agreement.txt") == ["no_entire_agreement"]


def test_no_severability_flagged():
    assert _kinds("no-severability.txt") == ["no_severability"]


def test_severability_reformation_flagged():
    assert _kinds("severability-reformation.txt") == [
        "severability_reformation"
    ]
    assert _report("severability-reformation.txt").severability_reformation


def test_no_waiver_protection_flagged():
    assert _kinds("no-waiver-protection.txt") == ["no_waiver_protection"]


def test_no_written_amendment_requirement_flagged():
    assert _kinds("no-written-amendment.txt") == [
        "no_written_amendment_requirement"
    ]


def test_oral_amendment_allowed_flagged():
    assert _kinds("oral-amendment.txt") == ["oral_amendment_allowed"]
    assert _report("oral-amendment.txt").oral_amendment_allowed


def test_unilateral_amendment_flagged():
    assert _kinds("unilateral-amendment.txt") == ["unilateral_amendment"]
    assert _report("unilateral-amendment.txt").unilateral_amendment


def test_third_party_beneficiaries_granted_flagged():
    name = "third-party-beneficiaries-granted.txt"
    assert _kinds(name) == ["third_party_beneficiaries_granted"]
    assert _report(name).third_party_beneficiaries == "granted"


def test_third_party_beneficiaries_unstated_flagged():
    name = "third-party-beneficiaries-unstated.txt"
    assert _kinds(name) == ["third_party_beneficiaries_unstated"]
    assert _report(name).third_party_beneficiaries == "unstated"


def test_no_counterparts_flagged():
    assert _kinds("no-counterparts.txt") == ["no_counterparts"]


def test_electronic_signatures_rejected_flagged():
    name = "electronic-signatures-rejected.txt"
    assert _kinds(name) == ["electronic_signatures_rejected"]
    assert _report(name).electronic_signatures_rejected


def test_headings_part_of_agreement_flagged():
    assert _kinds("headings-part-of-agreement.txt") == [
        "headings_part_of_agreement"
    ]


def test_construction_against_one_party_flagged():
    name = "construction-against-one-party.txt"
    assert _kinds(name) == ["construction_against_one_party"]
    assert _report(name).construction == "against_one_party"


def test_remedies_exclusive_flagged():
    assert _kinds("remedies-exclusive.txt") == ["remedies_exclusive"]
    assert _report("remedies-exclusive.txt").exclusive_remedies


def test_provider_terms_prevail_flagged():
    assert _kinds("provider-terms-prevail.txt") == [
        "provider_terms_prevail"
    ]
    assert _report("provider-terms-prevail.txt").provider_terms_prevail


def test_no_order_of_precedence_flagged():
    assert _kinds("no-order-of-precedence.txt") == [
        "no_order_of_precedence"
    ]


def test_silent_contract_reported_not_flagged():
    report = _report("silent.txt")
    assert report.kind == "silent"
    assert not report.checked
    assert report.issues == ()


def test_passing_mentions_are_not_general_provisions():
    # Severance pay, a jury waiver, a waiver of
    # subrogation and a sole warranty remedy are not
    # boilerplate.
    report = _report("passing-mention.txt")
    assert report.kind == "silent"
    assert report.issues == ()


def test_scattered_boilerplate_clauses_all_count():
    text = (
        "SERVICES AGREEMENT\n\n"
        "1. Services\n"
        "The provider shall provide the consulting services.\n\n"
        "2. Entire Agreement\n"
        "This agreement constitutes the entire agreement "
        "between the parties.\n\n"
        "3. Severability\n"
        "If any provision of this agreement is held invalid "
        "or unenforceable, that provision shall be severed "
        "and the remaining provisions shall continue in "
        "full force.\n"
    )
    report = check_general_provisions(text)
    assert report.kind == "present"
    assert report.entire_agreement
    assert report.severability
    assert report.clause_indices == (3, 4)


def test_markdown_report_complete():
    md = render_general_provisions_markdown(
        _report("complete.txt"), "complete.txt"
    )
    assert "# General Provisions" in md
    assert "General provisions: **General provisions present**" in md
    assert "- **Entire agreement:** Yes" in md
    assert "- **Third-party beneficiaries:** None" in md
    assert "No general-provisions issues" in md


def test_markdown_report_silent():
    md = render_general_provisions_markdown(_report("silent.txt"))
    assert "General provisions: **No general provisions**" in md
    assert "No general provisions found" in md


def test_markdown_report_lists_issues():
    md = render_general_provisions_markdown(
        _report("provider-terms-prevail.txt")
    )
    assert "[provider_terms_prevail]" in md


def test_json_report_shape():
    data = json.loads(
        render_general_provisions_json(_report("complete.txt"))
    )
    assert data["kind"] == "present"
    assert data["entire_agreement"] is True
    assert data["third_party_beneficiaries"] == "none"
    assert data["construction"] == "neutral"
    assert data["issues"] == []
    assert "entire agreement" in data["provisions"]


def test_json_report_lists_issue_kinds():
    data = json.loads(
        render_general_provisions_json(_report("oral-amendment.txt"))
    )
    assert [issue["kind"] for issue in data["issues"]] == [
        "oral_amendment_allowed"
    ]
    assert data["oral_amendment_allowed"] is True
