"""Tests for the assignment / change-of-control check."""

from __future__ import annotations

import json
from pathlib import Path

from legal_doc_reviewer.assignment import (
    assignment_to_dict,
    check_assignment,
    render_assignment_json,
    render_assignment_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures" / "assignment"
SAMPLE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_consent_without_reasonableness_is_an_issue():
    report = check_assignment(_read("consent-no-reasonableness.txt"))
    assert report.kind == "consent"
    assert report.consent_reasonableness is False
    assert report.affiliate_carveout is False
    assert report.change_of_control is False
    assert report.clause_indices == (3,)
    assert [issue.kind for issue in report.issues] == ["consent_no_reasonableness"]


def test_consent_with_reasonableness_is_clean():
    report = check_assignment(_read("consent-reasonable.txt"))
    assert report.kind == "consent"
    assert report.consent_reasonableness is True
    assert report.issues == ()


def test_free_assignment_by_either_party_is_clean():
    report = check_assignment(_read("free-either.txt"))
    assert report.kind == "free"
    assert report.freely_assignable_by == "either"
    assert report.consent_reasonableness is None
    assert report.issues == ()


def test_one_sided_free_assignment_is_an_issue():
    report = check_assignment(_read("one-sided.txt"))
    assert report.kind == "free"
    assert report.freely_assignable_by == "one"
    assert [issue.kind for issue in report.issues] == ["one_sided"]


def test_prohibition_without_carveout_is_an_issue():
    report = check_assignment(_read("prohibited-no-carveout.txt"))
    assert report.kind == "prohibited"
    assert report.affiliate_carveout is False
    assert [issue.kind for issue in report.issues] == ["prohibited_no_carveout"]


def test_prohibition_with_carveout_is_clean():
    report = check_assignment(_read("prohibited-carveout.txt"))
    assert report.kind == "prohibited"
    assert report.affiliate_carveout is True
    assert report.issues == ()


def test_change_of_control_needs_consent():
    report = check_assignment(_read("change-of-control.txt"))
    assert report.kind == "consent"
    assert report.change_of_control is True
    assert [issue.kind for issue in report.issues] == [
        "consent_no_reasonableness",
        "change_of_control_consent",
    ]


def test_ip_assignment_and_task_delegation_are_not_assignment_clauses():
    # Assigning ownership of the Work Product is about the
    # deliverable, not the contract; assigning tasks to a
    # subcontractor is delegation of work. Neither is an
    # assignment clause, so the check reports silence.
    report = check_assignment(_read("ip-assignment.txt"))
    assert report.kind == "silent"
    assert report.checked is False
    assert report.issues == ()
    assert report.clause_indices == ()


def test_unclear_assignment_clause_is_reported_not_guessed():
    report = check_assignment(_read("unclear.txt"))
    assert report.kind == "unclear"
    assert report.checked is True
    assert report.issues == ()


def test_sample_contract_is_silent_on_assignment():
    report = check_assignment(SAMPLE.read_text(encoding="utf-8"))
    assert report.kind == "silent"
    assert report.issues == ()


def test_no_assignment_clause_at_all_is_silent():
    report = check_assignment("SERVICES AGREEMENT\n\n1. Term\nThe term is 12 months.\n")
    assert report.kind == "silent"
    assert report.checked is False


def test_passive_voice_prohibition():
    report = check_assignment(
        "SERVICES AGREEMENT\n\n1. Assignment\n"
        "This Agreement may not be assigned by either party.\n"
    )
    assert report.kind == "prohibited"
    assert [issue.kind for issue in report.issues] == ["prohibited_no_carveout"]


def test_passive_voice_consent():
    report = check_assignment(
        "SERVICES AGREEMENT\n\n1. Assignment\n"
        "This Agreement may be assigned only with the prior written "
        "consent of the other party, which consent shall not be "
        "unreasonably withheld.\n"
    )
    assert report.kind == "consent"
    assert report.consent_reasonableness is True
    assert report.issues == ()


def test_assignment_heading_with_ip_heading_is_not_a_topic():
    report = check_assignment(
        "SERVICES AGREEMENT\n\n"
        "1. Assignment of Intellectual Property\n"
        "The Contractor hereby assigns all right, title and interest "
        "in the Work Product to the Company.\n"
    )
    assert report.kind == "silent"


def test_json_shape():
    report = check_assignment(_read("consent-no-reasonableness.txt"))
    data = assignment_to_dict(report)
    assert data["kind"] == "consent"
    assert data["consent_reasonableness"] is False
    assert data["clause_indices"] == [3]
    assert data["issues"][0]["kind"] == "consent_no_reasonableness"
    assert data["issues"][0]["clause_index"] == 3
    assert json.loads(render_assignment_json(report)) == data


def test_markdown_renders_facts_and_issues():
    md = render_assignment_markdown(
        check_assignment(_read("consent-no-reasonableness.txt")),
        "consent-no-reasonableness.txt",
    )
    assert "Assignment: **Assignment requires consent**" in md
    assert "Assignment clause(s): clause 3" in md
    assert "- **Consent must be reasonable:** No — not stated" in md
    assert "[consent_no_reasonableness]" in md


def test_markdown_silent_contract():
    md = render_assignment_markdown(
        check_assignment(SAMPLE.read_text(encoding="utf-8"))
    )
    assert "Assignment: **No assignment clause**" in md
    assert "leaves assignment to the background law" in md


def test_markdown_clean_contract_says_so():
    md = render_assignment_markdown(check_assignment(_read("free-either.txt")))
    assert "Assignment: **Assignment freely permitted**" in md
    assert "- **Freely assignable by:** Either party" in md
    assert "No assignment issues" in md
